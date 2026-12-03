import type { Capa, Finca } from '../api'
import { colorParcela, ha, pct } from '../formato'

function EstadoCatastro({ capa, nParcelas }: { capa?: Capa; nParcelas: number }) {
  if (!capa) return null
  if (capa.estado === 'ok') {
    return (
      <p className="aviso aviso-ok">
        Catastro consultado: la finca ocupa {nParcelas} {nParcelas === 1 ? 'parcela' : 'parcelas'}.
      </p>
    )
  }
  if (capa.estado === 'vacio') {
    return <p className="aviso aviso-info">{capa.motivo ?? 'El Catastro no tiene parcelas en esta zona.'}</p>
  }
  return (
    <p className="aviso aviso-alerta">
      <strong>No se ha podido consultar el Catastro.</strong> {capa.motivo} La finca se ha guardado con su
      superficie, pero sin el reparto por parcelas.
    </p>
  )
}

interface Props {
  finca: Finca
  resaltada: string | null
  onResaltar: (refcat: string | null) => void
}

export function DetalleFinca({ finca, resaltada, onResaltar }: Props) {
  const catastro = finca.capas.find((c) => c.capa === 'catastro')
  const suma = finca.parcelas.reduce((total, p) => total + p.ha_dentro, 0)

  return (
    <section className="tarjeta detalle">
      <div className="tarjeta-cabecera">
        <h2>{finca.nombre}</h2>
        <span className="cifra">{ha(finca.superficie_ha)}</span>
      </div>
      <p className="apagado pequeño">
        Coordenadas en {finca.crs} · superficie medida en {finca.huso_utm}
      </p>

      <EstadoCatastro capa={catastro} nParcelas={finca.parcelas.length} />

      {finca.parcelas.length > 0 && (
        <div className="tabla-contenedor">
          <table>
            <thead>
              <tr>
                <th>Parcela catastral</th>
                <th className="num">Dentro</th>
                <th className="num" title="Qué parte de la finca es esta parcela">
                  % finca
                </th>
                <th className="num" title="Qué parte de la parcela cae dentro de la finca">
                  % parcela
                </th>
              </tr>
            </thead>
            <tbody>
              {finca.parcelas.map((p, i) => (
                <tr
                  key={p.refcat}
                  className={p.refcat === resaltada ? 'resaltada' : undefined}
                  onMouseEnter={() => onResaltar(p.refcat)}
                  onMouseLeave={() => onResaltar(null)}
                >
                  <td>
                    <span className="muestra" style={{ background: colorParcela(i) }} />
                    {p.refcat}
                  </td>
                  <td className="num">{ha(p.ha_dentro)}</td>
                  <td className="num">{pct(p.pct_finca)}</td>
                  <td className="num">{pct(p.pct_parcela)}</td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr>
                <td>Total</td>
                <td className="num">{ha(suma)}</td>
                <td className="num">{pct(finca.parcelas.reduce((t, p) => t + p.pct_finca, 0))}</td>
                <td />
              </tr>
            </tfoot>
          </table>
        </div>
      )}
    </section>
  )
}
