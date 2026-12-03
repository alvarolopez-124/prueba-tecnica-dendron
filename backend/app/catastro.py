"""Cliente del servicio WFS de parcelas del Catastro.

El Catastro contesta con HTTP 200 casi siempre, también cuando algo va mal,
así que el estado lo decido mirando el contenido:

- Una FeatureCollection con parcelas es "ok" (sin parcelas, "vacio").
- Un ExceptionReport que dice "No records founded" es "vacio".
- Cualquier otra excepción, un código HTTP que no sea 200, algo que no es XML
  o un tiempo de espera agotado es "fallida".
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

# Los rectángulos grandes los parto en trozos. Probando, un cuadrado de 2x2 km
# tardaba unos 9 s y uno de 15x11 km no llegaba a responder.
TESELA_GRADOS = 0.01  # algo más de 1 km
MAX_TESELAS = 400


@dataclass
class Parcela:
    refcat: str
    area_catastro_m2: float | None
    geometria: Polygon | MultiPolygon  # ETRS89 en (lon, lat)


@dataclass
class RespuestaCatastro:
    estado: Estado
    motivo: str | None = None
    parcelas: list[Parcela] = field(default_factory=list)


class _Fallo(Exception):
    """El servicio ha fallado. El mensaje es el motivo que verá el usuario."""


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _anillo(pos_list: str) -> list[tuple[float, float]]:
    nums = [float(v) for v in pos_list.split()]
    if len(nums) % 2:
        raise _Fallo("El Catastro ha devuelto una geometría incompleta.")
    # Ojo: posList viene como latitud, longitud. Le doy la vuelta.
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
    """Traduce una respuesta del Catastro a un estado y su lista de parcelas."""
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
    """Parcelas que tocan un rectángulo dado en ETRS89 (lon, lat).

    Si el rectángulo es grande lo parto en trozos y junto lo que devuelve cada
    uno, sin repetir parcelas. Si falla un solo trozo doy todo por fallido:
    prefiero no dar resultado a dar uno incompleto que parezca bueno.
    """
    # Resto 1e-9 porque 0.02 / 0.01 da 2.0000000000000018 y saldría un trozo de más.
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
            # Con EPSG::4258 el Catastro quiere la latitud primero.
            bbox = f"{a:.7f},{b:.7f},{a + dlat:.7f},{b + dlon:.7f}"
            resp = _pedir({"typenames": "cp:CadastralParcel", "bbox": bbox})
            if resp.estado == "fallida":
                return resp
            for p in resp.parcelas:
                vistas.setdefault(p.refcat, p)
    if not vistas:
        return RespuestaCatastro("vacio", "El Catastro no tiene parcelas en esta zona.")
    return RespuestaCatastro("ok", None, list(vistas.values()))
