# Fincas forestales y Catastro

Demo de una plataforma de gestión forestal. Das de alta una finca con su límite (en WKT) y su sistema de coordenadas, y la aplicación calcula la superficie y la cruza con las parcelas del Catastro.

Lo que hay ahora mismo:

- `backend/`: el cálculo en Python (validación, cambio de coordenadas, superficies y cruce con el Catastro), la API con FastAPI y el comando de la Parte A.
- `frontend/`: la interfaz en React, con el formulario de alta, la lista de fincas y el mapa.
- `RESULTADOS.md` y `resultados.json`: las respuestas de la Parte A y cómo las he comprobado.

## Qué necesitas

- Python 3.11 o superior
- Node.js 20 o superior (para el frontend)
- Docker (para PostgreSQL)

## Puesta en marcha del backend

Desde la raíz del repositorio:

```bash
cd backend
python -m venv .venv
```

Activa el entorno:

```bash
# Windows (PowerShell)
.venv\Scripts\Activate.ps1

# Linux o macOS
source .venv/bin/activate
```

E instala las dependencias:

```bash
pip install -r requirements-dev.txt
```

En Windows, si `python` no está en el PATH, usa `py` en su lugar (`py -m venv .venv`).

## Arrancar la API

Primero levanta PostgreSQL desde la raíz del repositorio:

```bash
docker compose up -d
```

La base de datos queda escuchando en el puerto 5434. Elegí ese y no el 5432 para no chocar con un PostgreSQL que ya tengas instalado; si también estuviera ocupado, cámbialo con la variable `POSTGRES_PORT` y ajusta `DATABASE_URL` a juego.

Después, con el entorno activado y desde `backend/`:

```bash
uvicorn app.main:app --port 8000
```

La API queda en http://localhost:8000 y la documentación interactiva en http://localhost:8000/docs. La tabla se crea sola la primera vez.

Un ejemplo para probarla:

```bash
curl -X POST http://localhost:8000/fincas -H "content-type: application/json" -d '{"nombre": "Los Pinarejos", "crs": "EPSG:23030", "geometria": "POLYGON ((577778.48 4455865.50, 578228.48 4455865.50, 578228.48 4456065.50, 578008.48 4456065.50, 578008.48 4456265.50, 577778.48 4456265.50, 577778.48 4455865.50))"}'
curl http://localhost:8000/fincas
curl http://localhost:8000/fincas/1
```

Para simular que el Catastro falla, arranca la API apuntando a una dirección que no funcione. La finca se guarda igual, con la capa `catastro` en estado `fallida` y el motivo:

```bash
# Linux o macOS
CATASTRO_WFS_URL=http://127.0.0.1:9/caido uvicorn app.main:app --port 8000

# Windows (PowerShell)
$env:CATASTRO_WFS_URL = "http://127.0.0.1:9/caido"; uvicorn app.main:app --port 8000
```

(En PowerShell la variable se queda puesta en esa terminal; para volver al Catastro real, ciérrala o haz `Remove-Item Env:CATASTRO_WFS_URL`.)

### Qué devuelve

| Petición | Respuesta |
|---|---|
| `POST /fincas` con `{"nombre", "geometria", "crs"}` | 201 con la finca, o 422 con `{"detail": "..."}` si la entrada no vale |
| `GET /fincas` | 200 con `[{"id", "nombre", "superficie_ha"}]` |
| `GET /fincas/{id}` | 200 con la finca, o 404 si no existe |

Además de los campos que pide el contrato (`id`, `nombre`, `superficie_ha`, `parcelas` y `capas`), la finca trae algunos extra: la geometría en GeoJSON para el mapa (la de la finca y la de cada recorte de parcela), la superficie geodésica de control, el huso UTM usado y el sistema de coordenadas original.

Todos los errores tienen la misma forma, `{"detail": "mensaje"}`, también cuando el JSON está mal formado. Los mensajes están escritos para quien usa la aplicación, por ejemplo: «Falta el sistema de coordenadas (por ejemplo «EPSG:23030»). No lo suponemos porque, con otro sistema, la misma finca caería en un sitio distinto.»

## Arrancar la interfaz

Con la API ya en marcha (apartado anterior), abre otra terminal y desde la raíz del repositorio:

```bash
cd frontend
npm install
npm run dev
```

Y abre http://localhost:5173 en el navegador.

La interfaz habla con la API a través de `/api`, que Vite reenvía a http://localhost:8000. Si la API está en otro sitio, arranca Vite con la variable `API_URL` apuntando a ella.

Qué se puede hacer:

- Dar de alta una finca. El enlace «Cargar ejemplo» rellena el formulario con Los Pinarejos.
- Ver la lista de fincas guardadas y abrir cualquiera.
- Ver en el mapa la finca (línea discontinua) y las parcelas recortadas, cada una de un color. Al pasar el ratón por una fila de la tabla se resalta la parcela en el mapa, y al revés.
- Cambiar el fondo a la ortofoto del PNOA y superponer los lindes oficiales del Catastro, que sirven para comprobar a ojo que los recortes caen donde deben.

Si el Catastro falla, la finca aparece con un aviso naranja que explica qué ha pasado. Si la API no está arrancada, el formulario y la lista lo dicen.

## Parte A

Con el entorno activado y desde `backend/`:

```bash
python -m app.parte_a --verificar
```

Esto escribe `resultados.json` en la raíz del repositorio y saca por pantalla las comprobaciones que explico en [RESULTADOS.md](RESULTADOS.md). Necesita conexión, porque consulta el Catastro real.

## Tests

```bash
cd backend
python -m pytest
```

Tampoco necesitan PostgreSQL, porque usan SQLite en memoria. Y no llaman al Catastro: usan respuestas reales que guardé en `backend/tests/fixtures/` y simulan los fallos (errores HTTP, respuestas que no son XML, tiempos de espera agotados...).

## Configuración

Copia `.env.example` a `.env` si quieres cambiar algo. Las variables son:

| Variable | Para qué sirve |
|---|---|
| `CATASTRO_WFS_URL` | Dirección del servicio del Catastro. Cambiándola se pueden simular fallos. |
| `CATASTRO_TIMEOUT` | Segundos de espera antes de dar por caído el Catastro (20 por defecto). |
| `DATABASE_URL` | Conexión a PostgreSQL. |

## Decisiones

Algunas que conviene saber desde ya (iré añadiendo el resto):

- **Para ED50 uso la rejilla oficial del IGN**, que va dentro del repositorio (`backend/app/proj_grids/`). Así el resultado es el mismo en cualquier máquina, tenga o no Internet.
- **Las superficies se miden en el UTM del huso de cada geometría**, no siempre en el huso 30. En Canarias, medir en el huso 30 da un 4 % de más.
- **Las geometrías no válidas se rechazan, no se reparan.** Cada forma de reparar da una superficie distinta. En RESULTADOS.md hay un ejemplo con la finca dudosa, que puede salir de 0 a 9 ha según el método.
- **Si cualquier trozo de la consulta al Catastro falla, la capa entera queda como fallida.** Prefiero no dar un resultado a dar uno incompleto que parezca bueno.
- **La API está en Python (FastAPI) y no en Node.** El cálculo tenía que ser en Python, y así la API usa directamente el mismo código que la Parte A, sin un segundo lenguaje ni procesos que se llamen entre sí.
- **El resultado del análisis se guarda en columnas JSON de PostgreSQL**, sin PostGIS. Para lo que hace la demo (guardar y devolver fincas) no hace falta consultar geometrías dentro de la base de datos, y así la instalación es más sencilla.
- **Para el frontend elegí Vite, React con TypeScript y Leaflet**, sin librería de componentes: son cuatro pantallas y con CSS propio queda más ligero. TypeScript me ayuda a no desalinear los tipos con lo que devuelve la API.
- **En el mapa añadí la ortofoto del PNOA y los lindes del WMS del Catastro.** No lo pedía el enunciado, pero para una finca forestal la foto aérea es lo útil, y los lindes oficiales permiten ver de un vistazo si el cálculo cuadra.
- **El análisis se hace al dar de alta la finca**, dentro de la misma petición. Con fincas normales tarda un par de segundos; con fincas muy grandes podría tardar bastante más, y ahí convendría pasarlo a segundo plano.
