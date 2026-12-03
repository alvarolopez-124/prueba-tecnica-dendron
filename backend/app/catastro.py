"""Cliente del WFS INSPIRE de parcelas del Catastro.

El servicio responde casi siempre HTTP 200 aunque falle, así que el estado se
decide por el contenido:

* FeatureCollection                     -> "ok"     (o "vacio" si no trae parcelas)
* ExceptionReport con "No records founded" -> "vacio"
* cualquier otro ExceptionReport, HTTP != 200, respuesta que no es XML,
  XML inesperado o tiempo de espera agotado -> "fallida"
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Literal

import httpx
from defusedxml import ElementTree as SafeET
from shapely.geometry import MultiPolygon, Polygon

from . import config

Estado = Literal["ok", "vacio", "fallida"]

# Consultas por rectángulo más grandes que esto se trocean: el Catastro tarda
# ~9 s con 2x2 km y agota el tiempo con 15x11 km.
TESELA_GRADOS = 0.01  # ~1,1 km de latitud
MAX_TESELAS = 400


@dataclass
class Parcela:
    refcat: str
    area_catastro_m2: float | None
    geometria: Polygon | MultiPolygon  # ETRS89, lon/lat


@dataclass
class RespuestaCatastro:
    estado: Estado
    motivo: str | None = None
    parcelas: list[Parcela] = field(default_factory=list)


class _Fallo(Exception):
    """Fallo del servicio; el mensaje es el motivo para el usuario."""


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _anillo(pos_list: str) -> list[tuple[float, float]]:
    nums = [float(v) for v in pos_list.split()]
    if len(nums) % 2:
        raise _Fallo("El Catastro ha devuelto una geometría incompleta.")
    # posList viene en latitud, longitud: le damos la vuelta a (lon, lat).
    return [(nums[i + 1], nums[i]) for i in range(0, len(nums), 2)]


def _geometria(elem) -> Polygon | MultiPolygon:
    poligonos = []
    for patch in elem.iter():
        if _local(patch.tag) not in ("PolygonPatch", "Polygon"):
            continue
        exterior, interiores = None, []
        for hijo in patch:
            listas = [e.text for e in hijo.iter() if _local(e.tag) == "posList"]
            if not listas:
                continue
            if _local(hijo.tag) == "exterior":
                exterior = _anillo(listas[0])
            elif _local(hijo.tag) == "interior":
                interiores.append(_anillo(listas[0]))
        if exterior:
            poligonos.append(Polygon(exterior, interiores))
    if not poligonos:
        raise _Fallo("El Catastro ha devuelto una parcela sin geometría.")
    return poligonos[0] if len(poligonos) == 1 else MultiPolygon(poligonos)


def interpretar(status: int, contenido: bytes) -> RespuestaCatastro:
    """Convierte una respuesta HTTP del Catastro en estado + parcelas."""
    try:
        if status != 200:
            raise _Fallo(f"El Catastro ha respondido con un error (HTTP {status}).")
        try:
            raiz = SafeET.fromstring(contenido)
        except Exception:
            raise _Fallo("El Catastro ha devuelto una respuesta que no se puede leer (no es XML).")

        nombre = _local(raiz.tag)
        if nombre == "ExceptionReport":
            textos = " ".join(
                (e.text or "").strip() for e in raiz.iter() if _local(e.tag) == "ExceptionText"
            ).strip()
            if "no records founded" in textos.lower():
                return RespuestaCatastro("vacio", "El Catastro no tiene parcelas en esta zona.")
            raise _Fallo(f"El Catastro ha devuelto un error: {textos or 'sin detalle'}.")
        if nombre != "FeatureCollection":
            raise _Fallo("El Catastro ha devuelto una respuesta inesperada.")

        matched, returned = raiz.get("numberMatched"), raiz.get("numberReturned")
        if matched and returned and matched.isdigit() and matched != returned:
            raise _Fallo(
                f"El Catastro solo ha devuelto {returned} de {matched} parcelas; "
                "el resultado estaría incompleto."
            )

        parcelas = []
        for cp in raiz.iter():
            if _local(cp.tag) != "CadastralParcel":
                continue
            refcat = area = geom = None
            for hijo in cp:
                n = _local(hijo.tag)
                if n == "nationalCadastralReference":
                    refcat = (hijo.text or "").strip()
                elif n == "areaValue" and hijo.text:
                    area = float(hijo.text)
                elif n == "geometry":
                    geom = _geometria(hijo)
            if not refcat or geom is None:
                raise _Fallo("El Catastro ha devuelto una parcela sin referencia o sin geometría.")
            parcelas.append(Parcela(refcat, area, geom))

        if not parcelas:
            return RespuestaCatastro("vacio", "El Catastro no tiene parcelas en esta zona.")
        return RespuestaCatastro("ok", None, parcelas)
    except _Fallo as e:
        return RespuestaCatastro("fallida", str(e))


def _pedir(params: dict) -> RespuestaCatastro:
    base = {"service": "wfs", "version": "2", "request": "getfeature", "srsname": "EPSG::4258"}
    timeout = config.catastro_timeout()
    try:
        r = httpx.get(config.catastro_wfs_url(), params={**base, **params}, timeout=timeout)
    except httpx.TimeoutException:
        return RespuestaCatastro("fallida", f"El Catastro no ha respondido a tiempo ({timeout:g} s).")
    except httpx.HTTPError as e:
        return RespuestaCatastro("fallida", f"No se ha podido conectar con el Catastro ({type(e).__name__}).")
    return interpretar(r.status_code, r.content)


def parcela_por_refcat(refcat: str) -> RespuestaCatastro:
    return _pedir({"STOREDQUERIE_ID": "GetParcel", "refcat": refcat})


def parcelas_en_rectangulo(lon_min: float, lat_min: float, lon_max: float, lat_max: float) -> RespuestaCatastro:
    """Parcelas que tocan el rectángulo (en ETRS89 lon/lat).

    Si el rectángulo es grande se trocea en teselas y se juntan los
    resultados sin duplicados. Si cualquier tesela falla, el conjunto se da
    por fallido: un resultado a medias se confundiría con uno completo.
    """
    # El -1e-9 evita una tesela de más por errores de coma flotante
    # (p. ej. 0.02 / 0.01 = 2.0000000000000018).
    filas = max(1, math.ceil((lat_max - lat_min) / TESELA_GRADOS - 1e-9))
    cols = max(1, math.ceil((lon_max - lon_min) / TESELA_GRADOS - 1e-9))
    if filas * cols > MAX_TESELAS:
        return RespuestaCatastro(
            "fallida",
            "La finca es demasiado grande para consultarla de una vez en el Catastro.",
        )
    dlat, dlon = (lat_max - lat_min) / filas, (lon_max - lon_min) / cols
    vistas: dict[str, Parcela] = {}
    for i in range(filas):
        for j in range(cols):
            a, b = lat_min + i * dlat, lon_min + j * dlon
            # Con EPSG::4258 el Catastro espera latitud antes que longitud.
            bbox = f"{a:.7f},{b:.7f},{a + dlat:.7f},{b + dlon:.7f}"
            resp = _pedir({"typenames": "cp:CadastralParcel", "bbox": bbox})
            if resp.estado == "fallida":
                return resp
            for p in resp.parcelas:
                vistas.setdefault(p.refcat, p)
    if not vistas:
        return RespuestaCatastro("vacio", "El Catastro no tiene parcelas en esta zona.")
    return RespuestaCatastro("ok", None, list(vistas.values()))
