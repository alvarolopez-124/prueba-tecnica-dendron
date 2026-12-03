import { useCallback, useEffect, useState } from 'react'
import { api, ErrorApi, type Finca, type FincaResumen } from './api'
import { DetalleFinca } from './components/DetalleFinca'
import { FormularioAlta } from './components/FormularioAlta'
import { ListaFincas } from './components/ListaFincas'
import { Mapa } from './components/Mapa'

const mensaje = (err: unknown) => (err instanceof ErrorApi ? err.message : 'Algo ha fallado. Inténtalo de nuevo.')

export default function App() {
  const [fincas, setFincas] = useState<FincaResumen[] | null>(null)
  const [errorLista, setErrorLista] = useState<string | null>(null)
  const [finca, setFinca] = useState<Finca | null>(null)
  const [errorDetalle, setErrorDetalle] = useState<string | null>(null)
  const [resaltada, setResaltada] = useState<string | null>(null)

  const cargarLista = useCallback(() => {
    let vigente = true
    api
      .listar()
      .then((lista) => {
        if (!vigente) return
        setFincas(lista)
        setErrorLista(null)
      })
      .catch((err) => vigente && setErrorLista(mensaje(err)))
    // Si el componente se desmonta antes de que llegue la respuesta, la ignoro.
    return () => {
      vigente = false
    }
  }, [])

  useEffect(cargarLista, [cargarLista])

  async function elegir(id: number) {
    setErrorDetalle(null)
    try {
      setFinca(await api.ver(id))
    } catch (err) {
      setErrorDetalle(mensaje(err))
    }
  }

  function alCrear(nueva: Finca) {
    setFinca(nueva)
    cargarLista()
  }

  return (
    <div className="app">
      <header className="cabecera">
        <h1>Fincas forestales</h1>
        <p>Da de alta una finca y mira qué parcelas del Catastro ocupa.</p>
      </header>

      <aside className="panel">
        <FormularioAlta onCreada={alCrear} />
        <ListaFincas fincas={fincas} seleccionada={finca?.id ?? null} error={errorLista} onElegir={elegir} />
      </aside>

      <main className="contenido">
        <Mapa finca={finca} resaltada={resaltada} onResaltar={setResaltada} />
        {errorDetalle && <p className="aviso aviso-error">{errorDetalle}</p>}
        {finca ? (
          <DetalleFinca finca={finca} resaltada={resaltada} onResaltar={setResaltada} />
        ) : (
          <p className="apagado centrado">Elige una finca de la lista o da de alta una nueva para verla aquí.</p>
        )}
      </main>
    </div>
  )
}
