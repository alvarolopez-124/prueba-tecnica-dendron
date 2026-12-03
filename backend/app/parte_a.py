"""Parte A de la prueba: calcula las respuestas y las guarda en resultados.json.

Se lanza desde la carpeta backend/:

    python -m app.parte_a                  escribe ../resultados.json
    python -m app.parte_a --salida x.json  lo escribe en otro sitio
    python -m app.parte_a --verificar      además saca por pantalla las
                                           comprobaciones de RESULTADOS.md

Usa el Catastro real. Si el Catastro falla, el comando acaba con error y no
escribe nada, porque prefiero no tener fichero a tener uno con datos a medias.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pyproj import CRS
from pyproj.transformer import TransformerGroup

from . import analisis, catastro, geo

PINAREJOS = (
    "POLYGON ((577778.48 4455865.50, 578228.48 4455865.50, 578228.48 4456065.50, "
    "578008.48 4456065.50, 578008.48 4456265.50, 577778.48 4456265.50, 577778.48 4455865.50))"
)
PINAREJOS_CRS = "EPSG:23030"
OTRAS = ["27023A14100219", "38043A01700438"]
DUDOSA = "POLYGON ((578000 4456000, 578300 4456300, 578300 4456000, 578000 4456300, 578000 4456000))"
DUDOSA_CRS = None  # llega por correo sin decir en qué sistema está

RAIZ = Path(__file__).resolve().parents[2]


class CatastroNoDisponible(RuntimeError):
    pass


def calcular() -> dict:
    a = analisis.analizar(PINAREJOS, PINAREJOS_CRS)
    capa = a.capas[0]
    if capa["estado"] != "ok":
        raise CatastroNoDisponible(f"Capa catastro {capa['estado']}: {capa['motivo']}")

    otras = {}
    for ref in OTRAS:
        r = catastro.parcela_por_refcat(ref)
        if r.estado != "ok" or len(r.parcelas) != 1:
            raise CatastroNoDisponible(f"{ref}: {r.estado} {r.motivo}")
        p = r.parcelas[0]
        otras[ref] = {
            "superficie_calculada_m2": round(geo.area_utm_m2(p.geometria), 2),
            "superficie_catastro_m2": p.area_catastro_m2,
        }

    try:
        geom, crs = geo.validar_entrada(DUDOSA, DUDOSA_CRS)
        ha = round(geo.area_utm_m2(geo.a_etrs89(geom, crs)) / 10_000, 4)
        dudosa = {"aceptada": True, "superficie_ha": ha, "motivo": None}
    except geo.EntradaInvalida as e:
        dudosa = {"aceptada": False, "superficie_ha": None, "motivo": str(e)}

    return {
        "superficie_ha": a.superficie_ha,
        "parcelas": [p.contrato() for p in a.parcelas],
        "otras_parcelas": otras,
        "finca_dudosa": dudosa,
    }


# Comprobaciones que no se fían del cálculo principal. Los números que salen
# aquí son los que cuento en RESULTADOS.md.

def verificar() -> None:
    print("\n=== Comprobaciones ===")
    geom, crs = geo.validar_entrada(PINAREJOS, PINAREJOS_CRS)
    finca = geo.a_etrs89(geom, crs)

    print("\n1) Superficie de la finca por tres caminos")
    print(f"   Cuenta a mano en ED50/UTM30 (450x200 + 230x200): {450*200 + 230*200:,.2f} m²")
    print(f"   Shapely sobre las coordenadas ED50 originales:   {geom.area:,.2f} m²")
    print(f"   ETRS89/UTM30 tras la rejilla del IGN (la usada):  {geo.area_utm_m2(finca):,.2f} m²")
    print(f"   Geodésica sobre el elipsoide GRS80:               {geo.area_geodesica_m2(finca):,.2f} m²")

    resp = catastro.parcelas_en_rectangulo(*_bbox(finca))
    partes = analisis.cruzar(finca, resp.parcelas)
    utm = geo.crs_utm(finca)
    finca_m = geo.proyectar(finca, utm)
    print(f"\n2) Cruce: {len(resp.parcelas)} parcelas tocan el rectángulo, {len(partes)} tocan la finca")
    por_ref = {p.refcat: p for p in resp.parcelas}
    comunes = [finca_m.intersection(geo.proyectar(por_ref[x.refcat].geometria, utm)) for x in partes]
    suma = sum(c.area for c in comunes)
    union = comunes[0]
    for c in comunes[1:]:
        union = union.union(c)
    print(f"   Suma de partes comunes (sin redondear): {suma:,.4f} m²  vs finca {finca_m.area:,.4f} m²")
    print(f"   Unión de partes comunes:                {union.area:,.4f} m²  (solapes = {suma - union.area:.4f} m²)")
    print(f"   Hueco sin parcela dentro de la finca:   {finca_m.difference(union).area:.4f} m²")

    print("\n3) Mismas partes comunes recalculadas por vía geodésica (sin proyección)")
    peor = 0.0
    for x in partes:
        comun_ll = finca.intersection(por_ref[x.refcat].geometria)
        g = geo.area_geodesica_m2(comun_ll) / 10_000
        peor = max(peor, abs(g - x.ha_dentro) / x.ha_dentro)
        print(f"   {x.refcat}: UTM {x.ha_dentro:.4f} ha | geodésica {g:.4f} ha")
    print(f"   Mayor diferencia relativa: {100*peor:.3f} % (factor de escala UTM, esperado <0,1 %)")

    print("\n4) pct_parcela con la superficie del Catastro (areaValue) en vez de la geométrica")
    for x in partes:
        cat = x.superficie_catastro_m2
        alt = 100 * x.ha_dentro * 10_000 / cat
        print(f"   {x.refcat}: {x.pct_parcela:6.2f} % (geom) vs {alt:6.2f} % (areaValue)")

    print("\n5) Qué pasaría con otras transformaciones ED50 -> ETRS89")
    sin_rejilla = next(
        t for t in TransformerGroup(crs, geo.ETRS89, always_xy=True).transformers
        if "ED50 to ETRS89 (7)" in t.description
    )
    for nombre, op in [
        ("Sin cambio de datum (ED50 tratado como ETRS89)", "EPSG:25830"),
        ("Sin la rejilla del IGN (7 parámetros, ~1,5 m)", sin_rejilla),
    ]:
        if isinstance(op, str):
            mala = geo.a_etrs89(geom, CRS.from_user_input(op))
        else:
            mala = geo.aplicar(geom, op)
            d = geo.proyectar(mala, utm).exterior.coords[0]
            o = finca_m.exterior.coords[0]
            print(f"   (primer vértice desplazado {((d[0]-o[0])**2 + (d[1]-o[1])**2) ** 0.5:.3f} m)")
        r = catastro.parcelas_en_rectangulo(*_bbox(mala))
        res = analisis.cruzar(mala, r.parcelas)
        buenas = {p.refcat: p.ha_dentro for p in partes}
        dif = sum(abs(p.ha_dentro - buenas.get(p.refcat, 0)) for p in res) + sum(
            v for k, v in buenas.items() if k not in {p.refcat for p in res}
        )
        nuevas = sorted({p.refcat for p in res} - set(buenas))
        perdidas = sorted(set(buenas) - {p.refcat for p in res})
        print(f"   {nombre}: {len(res)} parcelas, ha mal asignadas ≈ {dif/2:.4f}")
        print(f"      aparecen: {nuevas or '-'} | desaparecen: {perdidas or '-'}")

    print("\n6) Otras parcelas: superficie según el huso usado")
    for ref in OTRAS:
        p = catastro.parcela_por_refcat(ref).parcelas[0]
        g = p.geometria
        h = geo.huso_utm(g.centroid.x)
        print(f"   {ref} (huso {h}): catastro {p.area_catastro_m2:,.0f} | UTM{h} {geo.area_utm_m2(g):,.2f}"
              f" | geodésica {geo.area_geodesica_m2(g):,.2f}"
              f" | en UTM30 {geo.proyectar(g, CRS.from_epsg(25830)).area:,.2f} m²")
    print()


def _bbox(g):
    m = analisis.MARGEN_BBOX
    x0, y0, x1, y1 = g.bounds
    return x0 - m, y0 - m, x1 + m, y1 + m


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--salida", type=Path, default=RAIZ / "resultados.json")
    ap.add_argument("--verificar", action="store_true", help="imprime comprobaciones independientes")
    args = ap.parse_args(argv)
    try:
        resultados = calcular()
    except CatastroNoDisponible as e:
        print(f"ERROR: el Catastro no ha respondido bien ({e}). No se escribe {args.salida}.", file=sys.stderr)
        return 1
    args.salida.write_text(json.dumps(resultados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Escrito {args.salida}")
    print(json.dumps(resultados, ensure_ascii=False, indent=2))
    if args.verificar:
        verificar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
