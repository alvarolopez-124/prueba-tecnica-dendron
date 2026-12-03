import { useState, type FormEvent } from 'react'
import { api, ErrorApi, type Finca } from '../api'

// Los sistemas de coordenadas más habituales en España. Si el tuyo no está,
// se puede escribir a mano con "Otro".
const SISTEMAS = [
  { codigo: 'EPSG:23030', nombre: 'ED50 / UTM huso 30 (planos y escrituras antiguas)' },
  { codigo: 'EPSG:23029', nombre: 'ED50 / UTM huso 29' },
  { codigo: 'EPSG:23031', nombre: 'ED50 / UTM huso 31' },
  { codigo: 'EPSG:25830', nombre: 'ETRS89 / UTM huso 30 (el oficial en la península)' },
  { codigo: 'EPSG:25829', nombre: 'ETRS89 / UTM huso 29 (Galicia y oeste)' },
  { codigo: 'EPSG:25831', nombre: 'ETRS89 / UTM huso 31 (Cataluña y Baleares)' },
  { codigo: 'EPSG:25828', nombre: 'ETRS89 / UTM huso 28 (Canarias)' },
  { codigo: 'EPSG:4258', nombre: 'ETRS89 en grados (longitud, latitud)' },
  { codigo: 'EPSG:4326', nombre: 'WGS84 en grados (el del GPS)' },
]
const OTRO = 'otro'

const EJEMPLO = {
  nombre: 'Los Pinarejos',
  crs: 'EPSG:23030',
  geometria:
    'POLYGON ((577778.48 4455865.50, 578228.48 4455865.50, 578228.48 4456065.50, ' +
    '578008.48 4456065.50, 578008.48 4456265.50, 577778.48 4456265.50, 577778.48 4455865.50))',
}

interface Props {
  onCreada: (finca: Finca) => void
}

export function FormularioAlta({ onCreada }: Props) {
  const [nombre, setNombre] = useState('')
  const [sistema, setSistema] = useState('')
  const [otroSistema, setOtroSistema] = useState('')
  const [geometria, setGeometria] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [enviando, setEnviando] = useState(false)

  function cargarEjemplo() {
    setNombre(EJEMPLO.nombre)
    setSistema(EJEMPLO.crs)
    setGeometria(EJEMPLO.geometria)
    setError(null)
  }

  async function enviar(e: FormEvent) {
    e.preventDefault()
    setError(null)
    const crs = sistema === OTRO ? otroSistema.trim() : sistema

    // Compruebo lo básico aquí para no hacer esperar al usuario. El resto
    // (geometría válida, sistema que existe...) lo valida la API.
    if (!nombre.trim()) return setError('Ponle un nombre a la finca.')
    if (!crs) return setError('Elige el sistema de coordenadas en el que están las coordenadas del límite.')
    if (!geometria.trim()) return setError('Pega el límite de la finca en formato WKT (POLYGON ...).')

    setEnviando(true)
    try {
      const finca = await api.crear({ nombre: nombre.trim(), geometria: geometria.trim(), crs })
      onCreada(finca)
      setNombre('')
      setGeometria('')
    } catch (err) {
      setError(err instanceof ErrorApi ? err.message : 'Algo ha fallado. Inténtalo de nuevo.')
    } finally {
      setEnviando(false)
    }
  }

  return (
    <form className="tarjeta formulario" onSubmit={enviar} noValidate>
      <div className="tarjeta-cabecera">
        <h2>Dar de alta una finca</h2>
        <button type="button" className="enlace" onClick={cargarEjemplo}>
          Cargar ejemplo
        </button>
      </div>

      <label>
        Nombre
        <input value={nombre} onChange={(e) => setNombre(e.target.value)} placeholder="Los Pinarejos" maxLength={200} />
      </label>

      <label>
        Sistema de coordenadas
        <select value={sistema} onChange={(e) => setSistema(e.target.value)}>
          <option value="">Elige uno…</option>
          {SISTEMAS.map((s) => (
            <option key={s.codigo} value={s.codigo}>
              {s.codigo} · {s.nombre}
            </option>
          ))}
          <option value={OTRO}>Otro (escribir el código)</option>
        </select>
      </label>
      {sistema === OTRO && (
        <label>
          Código del sistema
          <input value={otroSistema} onChange={(e) => setOtroSistema(e.target.value)} placeholder="EPSG:XXXX" />
        </label>
      )}

      <label>
        Límite de la finca (WKT)
        <textarea
          value={geometria}
          onChange={(e) => setGeometria(e.target.value)}
          rows={5}
          placeholder="POLYGON ((x1 y1, x2 y2, x3 y3, x1 y1))"
          spellCheck={false}
        />
      </label>

      {error && (
        <p className="aviso aviso-error" role="alert">
          {error}
        </p>
      )}

      <button type="submit" className="boton" disabled={enviando}>
        {enviando ? 'Calculando y consultando el Catastro…' : 'Dar de alta'}
      </button>
    </form>
  )
}
