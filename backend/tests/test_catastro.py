from pathlib import Path

import httpx
import pytest
import respx

from app import catastro

FIXTURES = Path(__file__).parent / "fixtures"
URL_FALSA = "http://catastro.test/wfs"


def fixture(nombre: str) -> bytes:
    return (FIXTURES / nombre).read_bytes()


@pytest.fixture(autouse=True)
def catastro_falso(monkeypatch):
    # Los tests no tocan nunca el Catastro de verdad.
    monkeypatch.setenv("CATASTRO_WFS_URL", URL_FALSA)
    monkeypatch.setenv("CATASTRO_TIMEOUT", "2")


def test_feature_collection_ok_y_coordenadas_en_lon_lat():
    r = catastro.interpretar(200, fixture("getparcel_lugo.xml"))
    assert r.estado == "ok"
    [p] = r.parcelas
    assert p.refcat == "27023A14100219"
    assert p.area_catastro_m2 == 18409
    # En el XML el primer punto es "42.930699 -7.620378" (lat, lon); tiene que darse la vuelta.
    assert p.geometria.exterior.coords[0] == (-7.620378, 42.930699)
    # El punto de referencia de la parcela (gml:pos) no debe colarse en el polígono.
    assert len(p.geometria.exterior.coords) == 86


def test_no_records_founded_es_vacio():
    r = catastro.interpretar(200, fixture("sin_registros.xml"))
    assert r.estado == "vacio"
    assert r.parcelas == []


def test_otra_excepcion_es_fallida_con_motivo():
    r = catastro.interpretar(200, fixture("excepcion_refcat.xml"))
    assert r.estado == "fallida"
    assert "Invalid length of REFCAT parameter" in r.motivo


@pytest.mark.parametrize("status", [400, 404, 500, 503])
def test_http_distinto_de_200_es_fallida(status):
    r = catastro.interpretar(status, fixture("getparcel_lugo.xml"))
    assert r.estado == "fallida"
    assert str(status) in r.motivo


@pytest.mark.parametrize("cuerpo", [b"<html><body>Error</body></html", b"", b"Service Unavailable"])
def test_respuesta_que_no_es_xml_es_fallida(cuerpo):
    assert catastro.interpretar(200, cuerpo).estado == "fallida"


def test_xml_inesperado_es_fallida():
    assert catastro.interpretar(200, b"<html><body>hola</body></html>").estado == "fallida"


def test_feature_collection_sin_parcelas_es_vacio():
    xml = b'<FeatureCollection xmlns="http://www.opengis.net/wfs/2.0" numberMatched="0" numberReturned="0"/>'
    assert catastro.interpretar(200, xml).estado == "vacio"


def test_resultado_incompleto_es_fallida():
    xml = fixture("getparcel_lugo.xml").replace(b'numberMatched="1"', b'numberMatched="5000"')
    r = catastro.interpretar(200, xml)
    assert r.estado == "fallida"
    assert "incompleto" in r.motivo


def test_parcela_con_hueco():
    xml = b"""<FeatureCollection xmlns="http://www.opengis.net/wfs/2.0"
      xmlns:gml="http://www.opengis.net/gml/3.2" xmlns:cp="http://inspire.ec.europa.eu/schemas/cp/4.0">
      <member><cp:CadastralParcel>
        <cp:areaValue uom="m2">10</cp:areaValue>
        <cp:geometry><gml:MultiSurface><gml:surfaceMember><gml:Surface><gml:patches><gml:PolygonPatch>
          <gml:exterior><gml:LinearRing><gml:posList>40 -3 40 -2.9 40.1 -2.9 40.1 -3 40 -3</gml:posList></gml:LinearRing></gml:exterior>
          <gml:interior><gml:LinearRing><gml:posList>40.04 -2.96 40.06 -2.96 40.06 -2.94 40.04 -2.94 40.04 -2.96</gml:posList></gml:LinearRing></gml:interior>
        </gml:PolygonPatch></gml:patches></gml:Surface></gml:surfaceMember></gml:MultiSurface></cp:geometry>
        <cp:nationalCadastralReference>X1</cp:nationalCadastralReference>
      </cp:CadastralParcel></member></FeatureCollection>"""
    r = catastro.interpretar(200, xml)
    assert r.estado == "ok"
    assert len(r.parcelas[0].geometria.interiors) == 1


@respx.mock
def test_tiempo_agotado_es_fallida():
    respx.get(URL_FALSA).mock(side_effect=httpx.ReadTimeout("lento"))
    r = catastro.parcela_por_refcat("27023A14100219")
    assert r.estado == "fallida"
    assert "a tiempo" in r.motivo


@respx.mock
def test_sin_conexion_es_fallida():
    respx.get(URL_FALSA).mock(side_effect=httpx.ConnectError("no hay red"))
    assert catastro.parcela_por_refcat("27023A14100219").estado == "fallida"


@respx.mock
def test_bbox_va_en_orden_lat_lon():
    ruta = respx.get(URL_FALSA).mock(return_value=httpx.Response(200, content=fixture("sin_registros.xml")))
    catastro.parcelas_en_rectangulo(-2.09, 40.24, -2.085, 40.245)
    bbox = ruta.calls.last.request.url.params["bbox"]
    assert bbox == "40.2400000,-2.0900000,40.2450000,-2.0850000"


@respx.mock
def test_rectangulo_grande_se_trocea_y_no_duplica():
    ruta = respx.get(URL_FALSA).mock(return_value=httpx.Response(200, content=fixture("getparcel_lugo.xml")))
    r = catastro.parcelas_en_rectangulo(-2.10, 40.20, -2.07, 40.22)  # sale en 3 x 2 trozos
    assert ruta.call_count == 6
    assert r.estado == "ok"
    assert [p.refcat for p in r.parcelas] == ["27023A14100219"]


@respx.mock
def test_si_falla_una_tesela_falla_todo():
    respx.get(URL_FALSA).mock(
        side_effect=[
            httpx.Response(200, content=fixture("getparcel_lugo.xml")),
            httpx.Response(503, content=b"caido"),
        ]
    )
    r = catastro.parcelas_en_rectangulo(-2.10, 40.20, -2.08, 40.21)
    assert r.estado == "fallida"
    assert r.parcelas == []
