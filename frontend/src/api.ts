import type { Geometry } from 'geojson'

export type EstadoCapa = 'ok' | 'vacio' | 'fallida'

export interface Parcela {
  refcat: string
  ha_dentro: number
  pct_finca: number
  pct_parcela: number
  geometria?: Geometry
}

export interface Capa {
  capa: string
  estado: EstadoCapa
  motivo: string | null
}

export interface Finca {
  id: number
  nombre: string
  superficie_ha: number
  parcelas: Parcela[]
  capas: Capa[]
  crs?: string
  huso_utm?: string
  superficie_geodesica_m2?: number
  geometria?: Geometry
}

export interface FincaResumen {
  id: number
  nombre: string
  superficie_ha: number
}

export interface NuevaFinca {
  nombre: string
  geometria: string
  crs: string | null
}

const BASE = import.meta.env.VITE_API_URL ?? '/api'

/** Error con un mensaje que se puede enseñar tal cual al usuario. */
export class ErrorApi extends Error {}

async function pedir<T>(ruta: string, opciones?: RequestInit): Promise<T> {
  let respuesta: Response
  try {
    respuesta = await fetch(BASE + ruta, {
      ...opciones,
      headers: { 'content-type': 'application/json', ...opciones?.headers },
    })
  } catch {
    throw new ErrorApi('No hay conexión con el servidor. Comprueba que la API está arrancada.')
  }

  // La API siempre contesta {"detail": "..."} cuando algo va mal. Si no llega
  // eso (por ejemplo, porque la API está parada y responde el proxy), pongo
  // un mensaje genérico según el código.
  const cuerpo = await respuesta.json().catch(() => null)
  if (respuesta.ok) return cuerpo as T
  if (cuerpo && typeof cuerpo.detail === 'string') throw new ErrorApi(cuerpo.detail)
  if (respuesta.status >= 500) {
    throw new ErrorApi('El servidor no está disponible ahora mismo. Comprueba que la API está arrancada.')
  }
  throw new ErrorApi(`Algo ha fallado (código ${respuesta.status}). Inténtalo de nuevo.`)
}

export const api = {
  listar: () => pedir<FincaResumen[]>('/fincas'),
  ver: (id: number) => pedir<Finca>(`/fincas/${id}`),
  crear: (finca: NuevaFinca) =>
    pedir<Finca>('/fincas', { method: 'POST', body: JSON.stringify(finca) }),
}
