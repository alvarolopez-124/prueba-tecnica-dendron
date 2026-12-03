"""Análisis de una finca: superficie y cruce con las parcelas del Catastro."""

from __future__ import annotations

from dataclasses import dataclass, field

from pyproj import Transformer
from shapely.geometry import mapping
from shapely.geometry.base import BaseGeometry

from . import catastro, geo

# Por debajo de esto (m²) una intersección es ruido numérico de bordes que se
# tocan, no superficie real compartida.
AREA_MINIMA_M2 = 0.01
# Margen del rectángulo de consulta, en grados (~10 m), para no perder
# parcelas por redondeos justo en el borde.
MARGEN_BBOX = 0.0001


@dataclass
class ParcelaEnFinca:
    refcat: str
    ha_dentro: float
    pct_finca: float
    pct_parcela: float
    superficie_parcela_m2: float
    superficie_catastro_m2: float | None
    geometria_recortada: dict  # GeoJSON, ETRS89 lon/lat

    def contrato(self) -> dict:
        return {
            "refcat": self.refcat,
            "ha_dentro": self.ha_dentro,
            "pct_finca": self.pct_finca,
            "pct_parcela": self.pct_parcela,
        }


@dataclass
class Analisis:
    superficie_m2: float
    superficie_ha: float
    superficie_geodesica_m2: float
    huso_utm: str
    geometria_etrs89: dict  # GeoJSON
    parcelas: list[ParcelaEnFinca] = field(default_factory=list)
    capas: list[dict] = field(default_factory=list)


def superficie(geom_etrs89: BaseGeometry) -> tuple[float, float, str]:
    utm = geo.crs_utm(geom_etrs89)
    return geo.area_utm_m2(geom_etrs89), geo.area_geodesica_m2(geom_etrs89), f"EPSG:{utm.to_epsg()}"


def cruzar(finca_etrs89: BaseGeometry, parcelas: list[catastro.Parcela]) -> list[ParcelaEnFinca]:
    """Recorta cada parcela con el polígono exacto de la finca.

    Todo se calcula en el UTM del huso de la finca, para que las superficies
    de la finca, de las partes comunes y de las parcelas sean comparables y
    los porcentajes de la finca sumen 100 % si el Catastro la cubre entera.
    """
    utm = geo.crs_utm(finca_etrs89)
    finca_m = geo.proyectar(finca_etrs89, utm)
    area_finca = finca_m.area
    inversa = Transformer.from_crs(utm, geo.ETRS89, always_xy=True)

    resultado = []
    for p in parcelas:
        parcela_m = geo.proyectar(p.geometria, utm)
        if not parcela_m.is_valid:
            # Geometría del Catastro defectuosa: no la reparamos en silencio,
            # pero tampoco podemos recortarla de forma fiable.
            raise ValueError(f"La geometría de la parcela {p.refcat} del Catastro no es válida.")
        comun = finca_m.intersection(parcela_m)
        if comun.area < AREA_MINIMA_M2:
            continue
        comun_ll = geo.aplicar(comun, inversa)
        resultado.append(
            ParcelaEnFinca(
                refcat=p.refcat,
                ha_dentro=round(comun.area / 10_000, 4),
                pct_finca=round(100 * comun.area / area_finca, 2),
                pct_parcela=round(100 * comun.area / parcela_m.area, 2),
                superficie_parcela_m2=round(parcela_m.area, 2),
                superficie_catastro_m2=p.area_catastro_m2,
                geometria_recortada=mapping(comun_ll),
            )
        )
    resultado.sort(key=lambda x: (-x.ha_dentro, x.refcat))
    return resultado


def analizar(wkt: str | None, crs: str | None) -> Analisis:
    """Valida la finca y la cruza con el Catastro.

    Lanza geo.EntradaInvalida si la entrada no se puede aceptar. Si el
    Catastro falla, NO lanza: devuelve la capa en estado "fallida".
    """
    geom, crs_obj = geo.validar_entrada(wkt, crs)
    finca = geo.a_etrs89(geom, crs_obj)
    area_m2, area_geod, huso = superficie(finca)

    analisis = Analisis(
        superficie_m2=round(area_m2, 2),
        superficie_ha=round(area_m2 / 10_000, 4),
        superficie_geodesica_m2=round(area_geod, 2),
        huso_utm=huso,
        geometria_etrs89=mapping(finca),
    )

    lon_min, lat_min, lon_max, lat_max = finca.bounds
    resp = catastro.parcelas_en_rectangulo(
        lon_min - MARGEN_BBOX, lat_min - MARGEN_BBOX, lon_max + MARGEN_BBOX, lat_max + MARGEN_BBOX
    )
    estado, motivo = resp.estado, resp.motivo
    if estado == "ok":
        try:
            analisis.parcelas = cruzar(finca, resp.parcelas)
        except ValueError as e:
            estado, motivo = "fallida", str(e)
        else:
            if not analisis.parcelas:
                estado, motivo = "vacio", "Hay parcelas cerca, pero ninguna dentro de la finca."
    analisis.capas = [{"capa": "catastro", "estado": estado, "motivo": motivo}]
    return analisis
