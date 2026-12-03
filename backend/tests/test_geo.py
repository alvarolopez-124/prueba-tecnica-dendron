import pytest
from pyproj import CRS
from shapely.geometry import box

from app import geo

PINAREJOS = (
    "POLYGON ((577778.48 4455865.50, 578228.48 4455865.50, 578228.48 4456065.50, "
    "578008.48 4456065.50, 578008.48 4456265.50, 577778.48 4456265.50, 577778.48 4455865.50))"
)
DUDOSA = "POLYGON ((578000 4456000, 578300 4456300, 578300 4456000, 578000 4456300, 578000 4456000))"


def test_ed50_usa_la_rejilla_oficial_del_ign():
    # Valor de referencia de la rejilla NTv2 SPED2ETV2 del IGN para el primer
    # vértice de la finca. Sin la rejilla, PROJ usaría la transformación de
    # 7 parámetros y el punto se movería ~0,2 m (2e-6°), fuera de la tolerancia.
    finca = geo.a_etrs89(geo.leer_geometria(PINAREJOS), geo.leer_crs("EPSG:23030"))
    lon, lat = finca.exterior.coords[0]
    assert lon == pytest.approx(-2.08679277, abs=1e-7)
    assert lat == pytest.approx(40.24776285, abs=1e-7)


def test_desplazamiento_ed50_etrs89_es_de_unos_235_m():
    finca = geo.a_etrs89(geo.leer_geometria(PINAREJOS), geo.leer_crs("EPSG:23030"))
    en_utm = geo.proyectar(finca, CRS.from_epsg(25830))
    x, y = en_utm.exterior.coords[0]
    desplazamiento = ((x - 577778.48) ** 2 + (y - 4455865.50) ** 2) ** 0.5
    assert desplazamiento == pytest.approx(235, abs=2)


def test_superficie_pinarejos():
    finca = geo.a_etrs89(geo.leer_geometria(PINAREJOS), geo.leer_crs("EPSG:23030"))
    # 450x200 + 230x200 = 136 000 m² medidos en la cuadrícula ED50.
    assert geo.area_utm_m2(finca) == pytest.approx(136_000, abs=2)
    # La geodésica difiere solo por el factor de escala UTM (<0,1 %).
    assert geo.area_geodesica_m2(finca) == pytest.approx(136_000, rel=1e-3)


@pytest.mark.parametrize("crs", [None, "", "   "])
def test_sin_crs_se_rechaza(crs):
    with pytest.raises(geo.EntradaInvalida, match="Falta el sistema de coordenadas"):
        geo.validar_entrada(PINAREJOS, crs)


def test_crs_desconocido_se_rechaza():
    with pytest.raises(geo.EntradaInvalida, match="No reconocemos"):
        geo.leer_crs("EPSG:999999")


def test_geometria_que_se_cruza_se_rechaza_sin_reparar():
    with pytest.raises(geo.EntradaInvalida, match="se cruza consigo mismo") as e:
        geo.leer_geometria(DUDOSA)
    # El punto se escribe legible, sin notación científica.
    assert "(578150, 4456150)" in str(e.value)


def test_finca_dudosa_informa_de_los_dos_problemas():
    with pytest.raises(geo.EntradaInvalida) as e:
        geo.validar_entrada(DUDOSA, None)
    assert "Falta el sistema de coordenadas" in str(e.value)
    assert "se cruza consigo mismo" in str(e.value)


@pytest.mark.parametrize(
    "wkt, texto",
    [
        ("esto no es wkt", "No se entiende la geometría"),
        ("POINT (1 2)", "tiene que ser un polígono"),
        ("LINESTRING (0 0, 1 1)", "tiene que ser un polígono"),
        ("POLYGON EMPTY", "vacía"),
        (None, "Falta la geometría"),
    ],
)
def test_wkt_no_valido(wkt, texto):
    with pytest.raises(geo.EntradaInvalida, match=texto):
        geo.leer_geometria(wkt)


def test_lat_lon_intercambiadas_se_detectan():
    # En WKT el orden es x=longitud, y=latitud. Al revés, cae fuera de España.
    wkt = "POLYGON ((40.24 -2.08, 40.25 -2.08, 40.25 -2.07, 40.24 -2.07, 40.24 -2.08))"
    with pytest.raises(geo.EntradaInvalida, match="no cae en España"):
        geo.a_etrs89(geo.leer_geometria(wkt), geo.leer_crs("EPSG:4258"))


def test_crs_equivocado_se_detecta():
    # Coordenadas UTM declaradas como grados.
    with pytest.raises(geo.EntradaInvalida):
        geo.a_etrs89(geo.leer_geometria(PINAREJOS), geo.leer_crs("EPSG:4326"))


def test_otros_crs_dan_la_misma_superficie():
    # La misma finca en ETRS89 UTM 30 y en grados debe medir lo mismo.
    finca = geo.a_etrs89(geo.leer_geometria(PINAREJOS), geo.leer_crs("EPSG:23030"))
    en_25830 = geo.proyectar(finca, CRS.from_epsg(25830))
    desde_25830 = geo.a_etrs89(en_25830, geo.leer_crs("EPSG:25830"))
    desde_4258 = geo.a_etrs89(finca, geo.leer_crs("EPSG:4258"))
    assert geo.area_utm_m2(desde_25830) == pytest.approx(geo.area_utm_m2(finca), rel=1e-9)
    assert geo.area_utm_m2(desde_4258) == pytest.approx(geo.area_utm_m2(finca), rel=1e-9)


@pytest.mark.parametrize(
    "lon, huso", [(-16.4, 28), (-7.6, 29), (-3.7, 30), (2.1, 31), (-18.1, 28), (4.3, 31)]
)
def test_huso_utm(lon, huso):
    assert geo.huso_utm(lon) == huso


def test_area_geodesica_resta_los_huecos():
    con_hueco = box(-3.71, 40.41, -3.70, 40.42).difference(box(-3.708, 40.412, -3.702, 40.418))
    sin_hueco = box(-3.71, 40.41, -3.70, 40.42)
    hueco = box(-3.708, 40.412, -3.702, 40.418)
    assert geo.area_geodesica_m2(con_hueco) == pytest.approx(
        geo.area_geodesica_m2(sin_hueco) - geo.area_geodesica_m2(hueco), rel=1e-9
    )
