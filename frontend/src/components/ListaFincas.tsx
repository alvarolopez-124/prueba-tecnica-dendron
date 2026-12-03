import type { FincaResumen } from '../api'
import { ha } from '../formato'

interface Props {
  fincas: FincaResumen[] | null
  seleccionada: number | null
  error: string | null
  onElegir: (id: number) => void
}

export function ListaFincas({ fincas, seleccionada, error, onElegir }: Props) {
  return (
    <section className="tarjeta">
      <h2>Fincas guardadas</h2>
      {error && <p className="aviso aviso-error">{error}</p>}
      {!error && fincas === null && <p className="apagado">Cargando…</p>}
      {fincas?.length === 0 && <p className="apagado">Todavía no hay ninguna. Da de alta la primera.</p>}
      {fincas && fincas.length > 0 && (
        <ul className="lista">
          {fincas.map((f) => (
            <li key={f.id}>
              <button
                className={f.id === seleccionada ? 'fila activa' : 'fila'}
                onClick={() => onElegir(f.id)}
              >
                <span>
                  <span className="apagado">#{f.id}</span> {f.nombre}
                </span>
                <span className="apagado">{ha(f.superficie_ha)}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
