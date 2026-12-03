from pathlib import Path

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from app import db
from app.main import app

FIXTURES = Path(__file__).parent / "fixtures"
URL_FALSA = "http://catastro.test/wfs"
PINAREJOS = (
    "POLYGON ((577778.48 4455865.50, 578228.48 4455865.50, 578228.48 4456065.50, "
    "578008.48 4456065.50, 578008.48 4456265.50, 577778.48 4456265.50, 577778.48 4455865.50))"
)
DUDOSA = "POLYGON ((578000 4456000, 578300 4456300, 578300 4456000, 578000 4456300, 578000 4456000))"


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.setenv("CATASTRO_WFS_URL", URL_FALSA)
    monkeypatch.setenv("CATASTRO_TIMEOUT", "2")
    db.configurar("sqlite://")  # base de datos nueva y en memoria para cada test
    with TestClient(app) as c:
        yield c


@pytest.fixture
def catastro_ok():
    with respx.mock(assert_all_called=False) as m:
        m.get(URL_FALSA).mock(
            return_value=httpx.Response(200, content=(FIXTURES / "bbox_pinarejos.xml").read_bytes())
        )
        yield m


def _alta(cliente, **cambios):
    cuerpo = {"nombre": "Los Pinarejos", "geometria": PINAREJOS, "crs": "EPSG:23030"}
    cuerpo.update(cambios)
    return cliente.post("/fincas", json=cuerpo)


def test_alta_devuelve_201_con_el_formato_del_contrato(cliente, catastro_ok):
    r = _alta(cliente)
    assert r.status_code == 201
    f = r.json()
    assert {"id", "nombre", "superficie_ha", "parcelas", "capas"} <= set(f)
    assert f["nombre"] == "Los Pinarejos"
    assert f["superficie_ha"] == pytest.approx(13.60, abs=0.005)
    assert len(f["parcelas"]) == 14
    for p in f["parcelas"]:
        assert {"refcat", "ha_dentro", "pct_finca", "pct_parcela"} <= set(p)
    assert f["capas"] == [{"capa": "catastro", "estado": "ok", "motivo": None}]


def test_lista_y_detalle(cliente, catastro_ok):
    id1 = _alta(cliente).json()["id"]
    id2 = _alta(cliente, nombre="Otra").json()["id"]

    r = cliente.get("/fincas")
    assert r.status_code == 200
    assert r.json() == [
        {"id": id1, "nombre": "Los Pinarejos", "superficie_ha": pytest.approx(13.60, abs=0.005)},
        {"id": id2, "nombre": "Otra", "superficie_ha": pytest.approx(13.60, abs=0.005)},
    ]

    r = cliente.get(f"/fincas/{id2}")
    assert r.status_code == 200
    assert r.json()["nombre"] == "Otra"
    assert len(r.json()["parcelas"]) == 14


def test_lista_vacia(cliente):
    assert cliente.get("/fincas").json() == []


@pytest.mark.parametrize("id_", ["999", "abc", "-1"])
def test_detalle_de_una_finca_que_no_existe_da_404(cliente, id_):
    r = cliente.get(f"/fincas/{id_}")
    assert r.status_code == 404
    assert isinstance(r.json()["detail"], str)


def test_sin_crs_da_422_y_no_guarda_nada(cliente, catastro_ok):
    r = _alta(cliente, crs=None)
    assert r.status_code == 422
    assert "sistema de coordenadas" in r.json()["detail"]
    assert cliente.get("/fincas").json() == []


def test_finca_dudosa_da_422_con_los_dos_motivos(cliente, catastro_ok):
    r = _alta(cliente, geometria=DUDOSA, crs=None)
    assert r.status_code == 422
    assert "sistema de coordenadas" in r.json()["detail"]
    assert "se cruza consigo mismo" in r.json()["detail"]


@pytest.mark.parametrize(
    "cambios, texto",
    [
        ({"nombre": ""}, "nombre"),
        ({"nombre": None}, "nombre"),
        ({"geometria": "hola"}, "No se entiende la geometría"),
        ({"geometria": None}, "Falta la geometría"),
        ({"crs": "EPSG:abc"}, "No reconocemos"),
        ({"crs": "EPSG:4326"}, "no cae en España"),
    ],
)
def test_entradas_no_validas_dan_422_con_mensaje(cliente, catastro_ok, cambios, texto):
    r = _alta(cliente, **cambios)
    assert r.status_code == 422
    assert texto in r.json()["detail"]


def test_cuerpo_que_no_es_json_da_422_con_mensaje_legible(cliente):
    r = cliente.post("/fincas", content=b"esto no es json", headers={"content-type": "application/json"})
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], str)


def test_campo_con_tipo_equivocado_da_422_legible(cliente):
    r = cliente.post("/fincas", json={"nombre": "x", "geometria": 123, "crs": "EPSG:23030"})
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], str)


@pytest.mark.parametrize(
    "respuesta",
    [
        httpx.Response(500, content=b"error"),
        httpx.Response(200, content=b"<html>mantenimiento</html>"),
        httpx.Response(200, content=b"no es xml"),
    ],
)
def test_si_el_catastro_falla_la_finca_se_guarda_con_la_capa_fallida(cliente, respuesta):
    with respx.mock() as m:
        m.get(URL_FALSA).mock(return_value=respuesta)
        r = _alta(cliente)
    assert r.status_code == 201
    f = r.json()
    assert f["superficie_ha"] == pytest.approx(13.60, abs=0.005)
    assert f["parcelas"] == []
    assert f["capas"][0]["estado"] == "fallida"
    assert f["capas"][0]["motivo"]
    # Y queda guardada.
    assert cliente.get(f"/fincas/{f['id']}").json()["capas"][0]["estado"] == "fallida"


def test_si_el_catastro_no_responde_a_tiempo(cliente):
    with respx.mock() as m:
        m.get(URL_FALSA).mock(side_effect=httpx.ReadTimeout("lento"))
        r = _alta(cliente)
    assert r.status_code == 201
    assert r.json()["capas"][0]["estado"] == "fallida"


def test_url_del_catastro_que_no_existe(cliente, monkeypatch):
    # Lo que harán los revisores: apuntar CATASTRO_WFS_URL a un sitio inválido.
    monkeypatch.setenv("CATASTRO_WFS_URL", "http://127.0.0.1:9/no-existe")
    r = _alta(cliente)
    assert r.status_code == 201
    assert r.json()["capas"][0]["estado"] == "fallida"


def test_zona_sin_parcelas_es_vacio(cliente):
    with respx.mock() as m:
        m.get(URL_FALSA).mock(
            return_value=httpx.Response(200, content=(FIXTURES / "sin_registros.xml").read_bytes())
        )
        r = _alta(cliente)
    assert r.status_code == 201
    assert r.json()["capas"][0]["estado"] == "vacio"


def test_misma_finca_en_otro_crs_da_el_mismo_resultado(cliente, catastro_ok):
    # Los Pinarejos convertidos a ETRS89 / UTM 30 (EPSG:25830).
    from app import geo
    from pyproj import CRS

    g = geo.a_etrs89(geo.leer_geometria(PINAREJOS), geo.leer_crs("EPSG:23030"))
    wkt_25830 = geo.proyectar(g, CRS.from_epsg(25830)).wkt
    a = _alta(cliente).json()
    b = _alta(cliente, geometria=wkt_25830, crs="EPSG:25830").json()
    assert b["superficie_ha"] == pytest.approx(a["superficie_ha"], abs=1e-4)
    assert [p["refcat"] for p in b["parcelas"]] == [p["refcat"] for p in a["parcelas"]]
