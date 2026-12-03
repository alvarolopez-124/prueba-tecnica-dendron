"""Validación de fincas, cambios de sistema de coordenadas y superficies.

Por dentro trabajo siempre en ETRS89 geográfico (EPSG:4258) y con el orden
x = longitud, y = latitud, aunque la norma del EPSG diga lo contrario. Las
superficies las mido en ETRS89 / UTM del huso donde cae cada geometría.
"""

from __future__ import annotations

import math
import re
from pathlib import Path

import numpy as np
import shapely
from pyproj import CRS, Geod, Transformer, datadir, network
from pyproj.aoi import AreaOfInterest
from pyproj.exceptions import CRSError
from shapely.geometry import MultiPolygon, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.geometry.polygon import orient

# Llevo la rejilla del IGN (ED50 a ETRS89) dentro del repo para que el cálculo
# sea el mismo en cualquier máquina, haya o no Internet. Sin ella PROJ tira de
# una transformación de 7 parámetros, menos precisa (unos 0,2 m de diferencia
# en Los Pinarejos). Más detalle en proj_grids/README.md.
GRIDS_DIR = Path(__file__).parent / "proj_grids"
datadir.append_data_dir(str(GRIDS_DIR))
network.set_network_enabled(False)

ETRS89 = CRS.from_epsg(4258)
GEOD = Geod(ellps="GRS80")  # el elipsoide de ETRS89

# Rectángulo amplio que cubre toda España, Canarias incluida. No pretende ser
# exacto: solo sirve para cazar coordenadas que no tienen sentido, como un
# sistema de coordenadas equivocado o la latitud y la longitud al revés.
ESPANA_BBOX = (-18.5, 27.4, 4.6, 44.0)


class EntradaInvalida(ValueError):
    """La finca no se puede aceptar. El mensaje lo lee el usuario, así que va en
    lenguaje llano."""


def leer_crs(crs: str | None) -> CRS:
    if crs is None or not str(crs).strip():
        raise EntradaInvalida(
            "Falta el sistema de coordenadas (por ejemplo «EPSG:23030»). "
            "No lo suponemos porque, con otro sistema, la misma finca caería "
            "en un sitio distinto."
        )
    try:
        resultado = CRS.from_user_input(str(crs).strip())
    except CRSError:
        raise EntradaInvalida(
            f"No reconocemos el sistema de coordenadas «{crs}». "
            "Indícalo con su código EPSG, por ejemplo «EPSG:25830»."
        ) from None
    if not (resultado.is_projected or resultado.is_geographic):
        raise EntradaInvalida(
            f"El sistema de coordenadas «{crs}» no sirve para situar una finca "
            "en el mapa. Usa uno geográfico o proyectado (UTM)."
        )
    return resultado


_MOTIVOS_GEOS = {
    "Self-intersection": "el límite se cruza consigo mismo",
    "Ring Self-intersection": "el límite se toca a sí mismo en un punto",
    "Too few points in geometry component": "tiene demasiado pocos vértices para formar un polígono",
    "Hole lies outside shell": "tiene un hueco que queda fuera del límite exterior",
    "Nested shells": "tiene polígonos metidos unos dentro de otros",
    "Interior is disconnected": "un hueco parte la finca en trozos separados",
    "Duplicate Rings": "tiene límites repetidos",
    "Nested holes": "tiene huecos metidos unos dentro de otros",
    "Invalid Coordinate": "tiene coordenadas no numéricas",
    "Ring is not closed": "el límite no está cerrado",
}


def _num(v: float) -> str:
    # Para que un punto salga como 4456150 y no como 4.45615e+06.
    return f"{v:.6f}".rstrip("0").rstrip(".")


def _explicar_invalidez(geom: BaseGeometry) -> str:
    # GEOS devuelve cosas como "Self-intersection[578150 4456150]"; lo traduzco.
    razon = shapely.is_valid_reason(geom)
    m = re.match(r"^(.*?)\[([-\d.eE+]+) ([-\d.eE+]+)\]$", razon)
    tipo, punto = (m.group(1), (float(m.group(2)), float(m.group(3)))) if m else (razon, None)
    texto = _MOTIVOS_GEOS.get(tipo, f"no es válida ({razon})")
    if punto:
        texto += f" cerca del punto ({_num(punto[0])}, {_num(punto[1])})"
    return texto


def leer_geometria(wkt: str | None) -> Polygon | MultiPolygon:
    """Lee el WKT y comprueba que es un polígono válido.

    Si no lo es, lo rechazo en vez de repararlo: cualquier arreglo automático
    cambia la superficie sin que nadie se entere.
    """
    if wkt is None or not str(wkt).strip():
        raise EntradaInvalida("Falta la geometría de la finca (un POLYGON en formato WKT).")
    try:
        geom = shapely.from_wkt(str(wkt).strip())
    except shapely.errors.GEOSException:
        raise EntradaInvalida(
            "No se entiende la geometría. Debe ser un polígono en formato WKT, "
            "por ejemplo: POLYGON ((x1 y1, x2 y2, x3 y3, x1 y1))."
        ) from None
    if geom.geom_type not in ("Polygon", "MultiPolygon"):
        raise EntradaInvalida(
            f"La geometría es de tipo {geom.geom_type}; una finca tiene que ser "
            "un polígono (POLYGON o MULTIPOLYGON)."
        )
    if geom.is_empty:
        raise EntradaInvalida("La geometría está vacía.")
    geom = shapely.force_2d(geom)
    if not geom.is_valid:
        raise EntradaInvalida(f"La geometría no es válida: {_explicar_invalidez(geom)}.")
    if geom.area == 0:
        raise EntradaInvalida("La geometría no tiene superficie (todos sus puntos están en línea).")
    return geom


def validar_entrada(wkt: str | None, crs: str | None) -> tuple[Polygon | MultiPolygon, CRS]:
    """Comprueba geometría y sistema de coordenadas. Si fallan los dos, avisa de
    los dos a la vez, para que el usuario no tenga que corregir y reintentar."""
    errores: list[str] = []
    geom = crs_obj = None
    try:
        crs_obj = leer_crs(crs)
    except EntradaInvalida as e:
        errores.append(str(e))
    try:
        geom = leer_geometria(wkt)
    except EntradaInvalida as e:
        errores.append(str(e))
    if errores:
        raise EntradaInvalida(" ".join(errores))
    return geom, crs_obj


NO_CAE_EN_ESPANA = (
    "Con el sistema de coordenadas indicado, la finca no cae en España. "
    "Suele pasar cuando el sistema de coordenadas no es el correcto o "
    "cuando la latitud y la longitud están intercambiadas."
)


def _en_espana(lon_min: float, lat_min: float, lon_max: float, lat_max: float) -> bool:
    e = ESPANA_BBOX
    return e[0] <= lon_min and lon_max <= e[2] and e[1] <= lat_min and lat_max <= e[3]


def _transformer(origen: CRS, destino: CRS, bounds: tuple[float, float, float, float]) -> Transformer:
    """Prepara la transformación para la zona donde está la geometría.

    Le paso a PROJ el área de interés para que escoja la transformación
    pensada para esa zona (con ED50 en España, la rejilla del IGN) y que la
    elección quede explícita en el código.
    """
    # Primero hago una conversión aproximada solo para saber dónde cae. Si no
    # cae en España no merece la pena seguir.
    aproximado = Transformer.from_crs(origen, ETRS89, always_xy=True)
    caja = aproximado.transform_bounds(*bounds, densify_pts=21)
    if not all(math.isfinite(v) for v in caja) or not _en_espana(*caja):
        raise EntradaInvalida(NO_CAE_EN_ESPANA)
    return Transformer.from_crs(origen, destino, always_xy=True, area_of_interest=AreaOfInterest(*caja))


def aplicar(geom: BaseGeometry, t: Transformer) -> BaseGeometry:
    def f(coords: np.ndarray) -> np.ndarray:
        x, y = t.transform(coords[:, 0], coords[:, 1], errcheck=True)
        return np.column_stack([x, y])

    return shapely.transform(geom, f)


def a_etrs89(geom: BaseGeometry, crs: CRS) -> BaseGeometry:
    """Pasa la geometría a ETRS89 (lon, lat) y comprueba que cae en España."""
    try:
        resultado = aplicar(geom, _transformer(crs, ETRS89, geom.bounds))
    except EntradaInvalida:
        raise
    except Exception:
        raise EntradaInvalida(
            "No se han podido convertir las coordenadas con el sistema indicado. "
            "Comprueba que el sistema de coordenadas es el correcto."
        ) from None
    if not _en_espana(*resultado.bounds):
        raise EntradaInvalida(NO_CAE_EN_ESPANA)
    if not resultado.is_valid:
        # Raro, pero puede pasar con vértices casi pegados. Tampoco lo reparo.
        raise EntradaInvalida(
            f"Al convertir las coordenadas la geometría deja de ser válida: {_explicar_invalidez(resultado)}."
        )
    return resultado


def huso_utm(lon: float) -> int:
    """Huso UTM de una longitud. Lo limito a 28-31, que son los de España (el
    extremo oeste de El Hierro cae técnicamente en el 27)."""
    huso = int(math.floor((lon + 180) / 6)) + 1
    return min(max(huso, 28), 31)


def crs_utm(geom_etrs89: BaseGeometry) -> CRS:
    """ETRS89 / UTM del huso donde cae el centroide de la geometría."""
    return CRS.from_epsg(25800 + huso_utm(geom_etrs89.centroid.x))


def proyectar(geom_etrs89: BaseGeometry, utm: CRS) -> BaseGeometry:
    t = Transformer.from_crs(ETRS89, utm, always_xy=True)
    return aplicar(geom_etrs89, t)


def area_utm_m2(geom_etrs89: BaseGeometry) -> float:
    """Superficie en m² en el UTM del huso de la propia geometría."""
    return proyectar(geom_etrs89, crs_utm(geom_etrs89)).area


def area_geodesica_m2(geom_etrs89: BaseGeometry) -> float:
    """Superficie en m² medida sobre el elipsoide, sin proyectar. La uso como
    control del cálculo en UTM."""
    poligonos = geom_etrs89.geoms if isinstance(geom_etrs89, MultiPolygon) else [geom_etrs89]
    total = 0.0
    for p in poligonos:
        # pyproj solo resta bien los huecos si el exterior va en sentido
        # antihorario y los huecos en horario; orient() lo garantiza.
        area, _ = GEOD.geometry_area_perimeter(orient(p, sign=1.0))
        total += area
    return abs(total)
