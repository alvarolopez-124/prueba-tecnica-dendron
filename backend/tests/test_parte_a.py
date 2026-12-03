import json
from pathlib import Path

import httpx
import pytest
import respx

from app import parte_a

FIXTURES = Path(__file__).parent / "fixtures"
URL_FALSA = "http://catastro.test/wfs"


def _respuesta(request: httpx.Request) -> httpx.Response:
    p = request.url.params
    nombre = {
        "27023A14100219": "getparcel_lugo.xml",
        "38043A01700438": "getparcel_tenerife.xml",
    }.get(p.get("refcat"), "bbox_pinarejos.xml")
    return httpx.Response(200, content=(FIXTURES / nombre).read_bytes())


@pytest.fixture(autouse=True)
def catastro_falso(monkeypatch):
    monkeypatch.setenv("CATASTRO_WFS_URL", URL_FALSA)


@respx.mock
def test_resultados_json_tiene_exactamente_el_formato_pedido(tmp_path):
    respx.get(URL_FALSA).mock(side_effect=_respuesta)
    salida = tmp_path / "resultados.json"
    assert parte_a.main(["--salida", str(salida)]) == 0
    r = json.loads(salida.read_text(encoding="utf-8"))

    assert set(r) == {"superficie_ha", "parcelas", "otras_parcelas", "finca_dudosa"}
    assert all(set(p) == {"refcat", "ha_dentro", "pct_finca", "pct_parcela"} for p in r["parcelas"])
    assert set(r["otras_parcelas"]) == {"27023A14100219", "38043A01700438"}
    for v in r["otras_parcelas"].values():
        assert set(v) == {"superficie_calculada_m2", "superficie_catastro_m2"}
    assert set(r["finca_dudosa"]) == {"aceptada", "superficie_ha", "motivo"}

    assert r["superficie_ha"] == pytest.approx(13.60, abs=0.005)
    assert sum(p["ha_dentro"] for p in r["parcelas"]) == pytest.approx(r["superficie_ha"], abs=0.001)
    assert r["otras_parcelas"]["27023A14100219"]["superficie_catastro_m2"] == 18409
    assert r["otras_parcelas"]["38043A01700438"]["superficie_calculada_m2"] == pytest.approx(1944084, rel=1e-4)
    assert r["finca_dudosa"]["aceptada"] is False
    assert r["finca_dudosa"]["superficie_ha"] is None


@respx.mock
def test_si_el_catastro_falla_no_se_escribe_nada(tmp_path):
    respx.get(URL_FALSA).mock(return_value=httpx.Response(503))
    salida = tmp_path / "resultados.json"
    assert parte_a.main(["--salida", str(salida)]) == 1
    assert not salida.exists()
