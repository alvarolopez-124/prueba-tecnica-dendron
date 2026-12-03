from pathlib import Path

import httpx
import pytest
import respx
from shapely import affinity
from shapely.geometry import box

from app import analisis, catastro, geo

FIXTURES = Path(__file__).parent / "fixtures"
URL_FALSA = "http://catastro.test/wfs"
PINAREJOS = (
    "POLYGON ((577778.48 4455865.50, 578228.48 4455865.50, 578228.48 4456065.50, "
    "578008.48 4456065.50, 578008.48 4456265.50, 577778.48 4456265.50, 577778.48 4455865.50))"
)


@pytest.fixture(autouse=True)
def catastro_falso(monkeypatch):
    monkeypatch.setenv("CATASTRO_WFS_URL", URL_FALSA)
    monkeypatch.setenv("CATASTRO_TIMEOUT", "2")


def test_cruce_con_finca_en_l_descarta_parcelas_del_hueco():
    # Una finca en L cerca de Madrid y tres parcelas: una dentro, otra a
    # medias y otra metida en el hueco de la L. Esa última está dentro del
    # rectángulo de la finca pero no la toca, así que no debe salir.
    finca = box(0, 0, 2, 1).union(box(0, 1, 1, 2))
    def escala(g):  # cada unidad son 0,001 grados, alrededor de (-3.7, 40.4)
        return affinity.translate(affinity.scale(g, 0.001, 0.001, origin=(0, 0)), -3.7, 40.4)

    finca = escala(finca)
    parcelas = [
        catastro.Parcela("DENTRO", None, escala(box(0, 0, 1, 1))),
        catastro.Parcela("MEDIAS", None, escala(box(1, 0, 3, 1))),
        catastro.Parcela("HUECO", None, escala(box(1.2, 1.2, 2, 2))),
    ]
    res = analisis.cruzar(finca, parcelas)
    por_ref = {p.refcat: p for p in res}
    assert set(por_ref) == {"DENTRO", "MEDIAS"}
    assert por_ref["DENTRO"].pct_parcela == pytest.approx(100, abs=0.01)
    assert por_ref["MEDIAS"].pct_parcela == pytest.approx(50, abs=0.05)
    # La finca mide 3 unidades: cada parcela se lleva un tercio y el resto
    # se queda sin parcela.
    assert por_ref["DENTRO"].pct_finca == pytest.approx(33.33, abs=0.05)
    assert por_ref["MEDIAS"].pct_finca == pytest.approx(33.33, abs=0.05)


@respx.mock
def test_pinarejos_completo_sin_red():
    respx.get(URL_FALSA).mock(
        return_value=httpx.Response(200, content=(FIXTURES / "bbox_pinarejos.xml").read_bytes())
    )
    a = analisis.analizar(PINAREJOS, "EPSG:23030")
    assert a.capas == [{"capa": "catastro", "estado": "ok", "motivo": None}]
    assert a.superficie_ha == pytest.approx(13.60, abs=0.005)
    assert len(a.parcelas) == 14
    assert sum(p.ha_dentro for p in a.parcelas) == pytest.approx(a.superficie_ha, abs=0.001)
    assert sum(p.pct_finca for p in a.parcelas) == pytest.approx(100, abs=0.05)
    mayor = a.parcelas[0]
    assert (mayor.refcat, mayor.ha_dentro) == ("16255A50900041", pytest.approx(2.7651, abs=1e-4))
    assert all(0 < p.pct_parcela <= 100 for p in a.parcelas)


@respx.mock
def test_si_el_catastro_falla_el_analisis_sigue_con_capa_fallida():
    respx.get(URL_FALSA).mock(return_value=httpx.Response(500, content=b"error"))
    a = analisis.analizar(PINAREJOS, "EPSG:23030")
    assert a.superficie_ha == pytest.approx(13.60, abs=0.005)
    assert a.parcelas == []
    assert a.capas[0]["estado"] == "fallida"
    assert a.capas[0]["motivo"]


@respx.mock
def test_zona_sin_parcelas_es_vacio():
    respx.get(URL_FALSA).mock(
        return_value=httpx.Response(200, content=(FIXTURES / "sin_registros.xml").read_bytes())
    )
    a = analisis.analizar(PINAREJOS, "EPSG:23030")
    assert a.capas[0]["estado"] == "vacio"


def test_entrada_invalida_no_llama_al_catastro():
    with respx.mock(assert_all_called=False) as m:
        ruta = m.get(URL_FALSA)
        with pytest.raises(geo.EntradaInvalida):
            analisis.analizar(PINAREJOS, None)
        assert not ruta.called
