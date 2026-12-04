# Fincas forestales y Catastro

A continuación explico el procedimiento y la arquitectura de la mini app

Demo de una plataforma de gestión forestal. Das de alta una finca con su límite (en WKT) y su sistema de coordenadas, y la aplicación calcula la superficie y la cruza con las parcelas del Catastro.

- `backend/`: el cálculo en Python (validación, cambio de coordenadas, superficies y cruce con el Catastro), la API con FastAPI y el comando de la Parte A
- `frontend/`: la interfaz en React con el formulario de alta, la lista de fincas y el mapa
- [RESULTADOS.md](RESULTADOS.md) y [resultados.json](resultados.json): las respuestas de la Parte A y cómo las he comprobado
- [AI_LOG.md](AI_LOG.md): cómo he usado la IA y dónde se equivocó

## Arranque con un comando

Solo hace falta Docker: en Windows y Mac Docker Desktop, abierto antes de lanzar nada (si no lo está el script te avisa), y en Linux Docker Engine con el plugin de Compose. Si no quieres instalar Docker más abajo están los pasos para arrancarlo a mano.

Desde la raíz del repo:

```bash
./iniciar.sh                                                # Linux o macOS
powershell -ExecutionPolicy Bypass -File .\iniciar.ps1      # Windows
```

Construye y levanta la base de datos, la API y el frontend, espera a que todo esté listo y abre el navegador en la aplicación. La primera vez tarda unos minutos porque tiene que construir las imágenes, las siguientes es casi inmediato.

- Aplicación: http://localhost:3000
- API: http://localhost:8000 (documentación interactiva (Mini Swagger) en http://localhost:8000/docs)

Para probarla dale a «Cargar ejemplo» y luego a «Dar de alta».

Si prefieres no usar el script vale con Docker Compose directamente:

```bash
docker compose up -d
```

y abrir http://localhost:3000 cuando acabe. La primera vez construye las imágenes él solo. Las diferencias con el script:

- No abre el navegador ni te dice las direcciones
- No comprueba si Docker está abierto, si no lo está te sale el error de Docker tal cual
- Si actualizas el repo no reconstruye las imágenes, para eso `docker compose up -d --build`

El script por dentro hace `docker compose up -d --build --wait` y además desactiva las atestaciones de BuildKit (`BUILDX_NO_DEFAULT_ATTESTATIONS=1`). Sin eso cada build sale con un id distinto aunque no cambie nada y al relanzarlo se recreaban la API y la web, cortando a quien tuviera la página abierta.

Una vez construido también se puede manejar desde Docker Desktop: en *Containers* sale el proyecto con sus tres contenedores (db, api y web) y desde ahí se arranca, se para y se ven los logs.

Para pararlo todo:

```bash
docker compose down        # las fincas guardadas se conservan
docker compose down -v     # lo borra todo, fincas incluidas
```

Si algún puerto está ocupado se cambia con `WEB_PORT`, `API_PORT` o `POSTGRES_PORT`, por ejemplo `WEB_PORT=3001 ./iniciar.sh` (en PowerShell `$env:WEB_PORT = "3001"` y luego el script). Yo tuve que evitar el 8080 y el 5432 porque en mi máquina los usa otro programa, por eso el frontend va en el 3000 y PostgreSQL en el 5434.

Para simular que el Catastro falla con Docker, reinicia solo la API con otra dirección:

```bash
CATASTRO_WFS_URL=http://127.0.0.1:9/caido docker compose up -d api                       # Linux o macOS
$env:CATASTRO_WFS_URL = "http://127.0.0.1:9/caido"; docker compose up -d api             # Windows (PowerShell)
```

Y para volver al Catastro real, lo mismo sin la variable (en PowerShell antes `Remove-Item Env:CATASTRO_WFS_URL`).

## Arranque manual (sin Docker o para desarrollo)

Si prefieres no usar Docker para todo, o quieres tocar el código, hace falta Python 3.11 o superior, Node.js 20 o superior y PostgreSQL. Abre tres terminales en la raíz del repo.

En la primera la base de datos:

```bash
docker compose up -d db
```

Ojo con el `db` del final: sin él Docker levanta también su propia API y su frontend, y la API chocaría con la que arrancas a mano en el puerto 8000.

Si no quieres o no puedes usar Docker ni para la base de datos hay dos alternativas:

- Un PostgreSQL que ya tengas instalado. Crea una base de datos vacía y pon su dirección en `DATABASE_URL` antes de arrancar la API, por ejemplo `postgresql+psycopg://usuario:contraseña@localhost:5432/fincas`. La tabla se crea sola
- SQLite, para probar sin instalar nada. Arranca la API con `DATABASE_URL=sqlite:///fincas.db` y las fincas se guardan en un fichero `backend/fincas.db`. Para echar un vistazo vale, pero la aplicación está pensada para PostgreSQL

  ```bash
  DATABASE_URL=sqlite:///fincas.db uvicorn app.main:app --port 8000                  # Linux o macOS
  $env:DATABASE_URL = "sqlite:///fincas.db"; uvicorn app.main:app --port 8000        # Windows (PowerShell)
  ```

En la segunda, la API:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # en Windows (PowerShell): .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
uvicorn app.main:app --port 8000
```

En la tercera, la interfaz:

```bash
cd frontend
npm install
npm run dev
```

Abre http://localhost:5173 (en modo desarrollo el frontend va en el 5173, no en el 3000) y dale a «Cargar ejemplo» y luego a «Dar de alta». La API con su documentación interactiva está en http://localhost:8000/docs

Por si algo no arranca:

- En Windows, si `python` no está en el PATH usa `py` (`py -m venv .venv`). Si PowerShell no te deja activar el entorno ejecuta antes `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`
- PostgreSQL queda en el puerto **5434**, no en el 5432. Lo cambié porque en mi máquina el 5432 lo tenía pillado otro programa y la API se habría conectado a una base de datos que no era la suya. Si el 5434 también está ocupado cambia `POSTGRES_PORT` y `DATABASE_URL` (ver Configuración)

## La API

| Petición | Respuesta |
|---|---|
| `POST /fincas` con `{"nombre", "geometria", "crs"}` | 201 con la finca, o 422 con `{"detail": "..."}` si la entrada no vale |
| `GET /fincas` | 200 con `[{"id", "nombre", "superficie_ha"}]` |
| `GET /fincas/{id}` | 200 con la finca, o 404 si no existe |

Un ejemplo:

```bash
curl -X POST http://localhost:8000/fincas -H "content-type: application/json" -d '{"nombre": "Los Pinarejos", "crs": "EPSG:23030", "geometria": "POLYGON ((577778.48 4455865.50, 578228.48 4455865.50, 578228.48 4456065.50, 578008.48 4456065.50, 578008.48 4456265.50, 577778.48 4456265.50, 577778.48 4455865.50))"}'
curl http://localhost:8000/fincas
curl http://localhost:8000/fincas/1
```

Aparte de lo que pide el contrato (`id`, `nombre`, `superficie_ha`, `parcelas` y `capas`) la finca trae algunos campos de más: la geometría en GeoJSON para el mapa (la de la finca y la de cada recorte), la superficie geodésica de control, el huso UTM usado y el sistema de coordenadas original. La tabla se crea sola la primera vez que arranca.

Todos los errores tienen la misma forma, `{"detail": "mensaje"}`, también cuando el JSON llega mal formado. Los mensajes están pensados para quien usa la aplicación, no para un programador. Por ejemplo con la finca dudosa del enunciado sale esto:

> Falta el sistema de coordenadas (por ejemplo «EPSG:23030»). No lo suponemos porque, con otro sistema, la misma finca caería en un sitio distinto. La geometría no es válida: el límite se cruza consigo mismo cerca del punto (578150, 4456150).

Ojo con el orden en el WKT: va siempre primero la x y luego la y. Con sistemas en grados (EPSG:4258 o EPSG:4326) eso es longitud y luego latitud. Si llegan al revés la finca cae fuera de España y la API lo dice

### Simular que el Catastro falla

Arranca la API apuntando a una dirección que no funcione. La finca se guarda igual con 201, la capa `catastro` en `fallida` y el motivo:

```bash
# Linux o macOS
CATASTRO_WFS_URL=http://127.0.0.1:9/caido uvicorn app.main:app --port 8000

# Windows (PowerShell)
$env:CATASTRO_WFS_URL = "http://127.0.0.1:9/caido"; uvicorn app.main:app --port 8000
```

En PowerShell la variable se queda puesta en esa terminal, para volver al Catastro real ciérrala o haz `Remove-Item Env:CATASTRO_WFS_URL`.

Lo he probado con un servidor que no existe, con uno que responde 503 y con una página que no es XML. En los tres casos la finca se guarda con su superficie y el motivo se entiende.

## La interfaz

- Dar de alta una finca. El enlace «Cargar ejemplo» rellena el formulario con Los Pinarejos
- Ver la lista de fincas guardadas y abrir cualquiera
- Ver en el mapa la finca (en línea discontinua) y las parcelas recortadas, cada una de un color. Si pasas el ratón por una fila de la tabla se resalta la parcela en el mapa y al revés
- Cambiar el fondo a la ortofoto del PNOA y poner encima los lindes oficiales del Catastro, que vienen muy bien para ver a ojo que los recortes caen donde tienen que caer

Si el Catastro falla la finca sale con un aviso naranja que explica qué ha pasado. Si la API no está arrancada lo dicen el formulario y la lista.

La interfaz habla con la API por `/api`, que Vite reenvía a http://localhost:8000. Si tienes la API en otro sitio arranca Vite con la variable `API_URL` apuntando a ella.

## Parte A

Con el entorno activado y desde `backend/`:

```bash
python -m app.parte_a --verificar
```

Escribe `resultados.json` en la raíz del repo y saca por pantalla las comprobaciones que cuento en [RESULTADOS.md](RESULTADOS.md). Necesita conexión porque consulta el Catastro real, y si el Catastro falla no escribe nada.

## Tests

```bash
cd backend
python -m pytest
```

Son 73 tests y tardan unos 10 segundos. No necesitan PostgreSQL (usan SQLite en memoria) ni llaman al Catastro: tiran de respuestas reales que guardé en `backend/tests/fixtures/` y simulan los fallos (errores HTTP, respuestas que no son XML, tiempos de espera agotados, consultas incompletas...).

Cubren el cálculo (transformación con la rejilla del IGN, superficies, husos, validación), el cliente del Catastro (los tres estados y el orden latitud/longitud), el cruce con una finca en L, el formato exacto de `resultados.json` y el contrato entero de la API, fallos del Catastro incluidos.

En cada push GitHub Actions pasa los tests con Python 3.11 y 3.13, el linter y el build del frontend, y construye las imágenes de Docker.

## Configuración

Copia `.env.example` a `.env` si quieres cambiar algo. Si ya tienes alguna de estas variables puesta en el entorno, manda sobre el `.env`.

| Variable | Para qué sirve |
|---|---|
| `CATASTRO_WFS_URL` | Dirección del servicio del Catastro. Cambiándola se pueden simular fallos |
| `CATASTRO_TIMEOUT` | Segundos de espera antes de dar por caído el Catastro (20 por defecto) |
| `DATABASE_URL` | Conexión a la base de datos. Por defecto la de `docker compose` |
| `POSTGRES_PORT` | Puerto en el que `docker compose` publica PostgreSQL (5434 por defecto) |
| `API_PORT` | Puerto de la API con Docker (8000 por defecto) |
| `WEB_PORT` | Puerto del frontend con Docker (3000 por defecto) |

## Decisiones

### Cálculo

- Para ED50 uso la rejilla oficial del IGN que va dentro del repo (`backend/app/proj_grids/`). Así sale lo mismo en cualquier máquina, haya Internet o no. Sin ella PROJ usa una transformación aproximada que en Los Pinarejos mueve la finca unos 0,2 m
- Las superficies se miden en el UTM del huso de cada geometría, no siempre en el 30. En Canarias medir en el huso 30 da un 4 % de más. La superficie geodésica la calculo también como control
- El cruce lo hago en el UTM de la finca. Finca, recortes y parcelas se miden en el mismo plano, así que los porcentajes de la finca suman 100 si el Catastro la cubre entera (con Los Pinarejos pasa)
- Las geometrías no válidas se rechazan, no se reparan. Cada forma de repararlas da una superficie distinta, la finca dudosa puede salir entre 0 y 9 ha según el método (está en RESULTADOS.md)
- Si con el sistema que me dan la finca no cae en España la rechazo. Es lo más fiable que encontré para pillar un sistema de coordenadas equivocado o la latitud y la longitud al revés

### Catastro

- El estado lo decido por lo que trae la respuesta y no por el código HTTP, porque el Catastro devuelve 200 casi siempre
- Los rectángulos grandes los parto en trozos de algo más de 1 km. Probando, uno de 2×2 km tardaba unos 9 segundos y uno de 15×11 km directamente no respondía
- Si falla un solo trozo toda la capa queda como fallida. Prefiero no dar resultado a dar uno incompleto que parezca bueno. Por lo mismo, si el Catastro dice que hay más parcelas de las que devuelve también la doy por fallida

### Aplicación

- La API va en Python (FastAPI) y no en Node. El enunciado deja elegir y lo tuve claro por varias razones:
  - el cálculo tenía que ser en Python sí o sí. Con la API en Python la usa directamente, es el mismo código que genera `resultados.json`. Con Node habría tenido dos opciones, rehacer el cálculo en JavaScript (y mantener dos versiones que pueden dar resultados distintos) o llamar a Python desde Node como proceso aparte o como otro servicio, que son más piezas que se pueden romper
  - las librerías geográficas de Python (Shapely y pyproj, que usan GEOS y PROJ por debajo) son el estándar para esto. pyproj es la que me deja usar la rejilla oficial del IGN y elegir la transformación según la zona
  - FastAPI valida la entrada y genera sola la documentación interactiva en `/docs`, que viene muy bien para que cualquiera pruebe el contrato sin escribir código. Y con su `TestClient` los tests del contrato son tests normales de pytest, igual que los del cálculo
  - Flask o Django también valdrían, pero Flask me obligaba a montar a mano la validación y la documentación, y Django es demasiado para tres endpoints

  Node sí está en el proyecto, pero solo para el frontend: React se construye y se sirve con Vite, que funciona sobre Node.js
- El resultado del análisis se guarda en columnas JSON de PostgreSQL, sin PostGIS. Para lo que hace la demo (guardar y devolver fincas) no hace falta consultar geometrías dentro de la base de datos y la instalación es más sencilla
- El análisis se hace dentro del `POST`. Con fincas normales tarda un par de segundos. Me planteé pasarlo a segundo plano pero entonces el `POST` devolvería la capa en un estado «pendiente» que no está en el contrato, y no quería arriesgarme con la comprobación automática. Lo dejo en lo que haría con más tiempo
- Para el frontend Vite, React con TypeScript y Leaflet, sin librería de componentes. Son pocas pantallas y con CSS propio queda más ligero. TypeScript me ayuda a no desalinear los tipos con lo que devuelve la API
- En el mapa metí la ortofoto del PNOA y los lindes del Catastro. No lo pedía el enunciado, pero para una finca forestal la foto aérea es lo que sirve y con los lindes oficiales se ve de un vistazo si el cálculo cuadra

## Limitaciones

- El análisis bloquea la petición. Una finca de varios kilómetros puede tardar más de un minuto, y a partir de unos 20×20 km la consulta al Catastro se da por fallida para no hacer cientos de peticiones
- Si el Catastro falló al dar de alta una finca no hay forma de volver a analizarla, habría que darla de alta otra vez
- Una finca que cruza dos husos UTM se mide en el huso de su centroide. Cerca del límite entre husos el error sigue siendo pequeño, pero para fincas muy alargadas sería mejor tirar directamente de la superficie geodésica
- La rejilla que incluyo es la de ED50 en la península y Baleares. Para otros sistemas antiguos PROJ usa la mejor transformación que tenga
- No hay usuarios, ni edición, ni borrado, ni paginación en la lista de fincas
- La tabla se crea al arrancar (`create_all`), sin migraciones
- El frontend no tiene tests automáticos. En la CI pasa el linter, la comprobación de tipos y el build, y lo he probado a mano y con capturas en el navegador (alta, error de geometría, API caída y mapa con los lindes del Catastro)
- Los fondos del mapa (OpenStreetMap, PNOA y Catastro) necesitan Internet

## Lo que haría con más tiempo

Le he dedicado unas 5 horas, dentro de las 4 a 6 que pide el enunciado. Lo que queda fuera es esto:

- Pasar el análisis a segundo plano con una cola (Celery o RQ con Redis, por ejemplo). El `POST` respondería al momento con la capa en `pendiente` y la interfaz iría preguntando hasta que acabe. Y de paso un endpoint para reanalizar las fincas cuya capa quedó `fallida`
- PostGIS, en cuanto hiciera falta consultar en la base de datos cosas como «qué fincas tocan esta parcela» o «fincas en este municipio»
- El cruce con Red Natura 2000 que propone el enunciado. Encaja como una capa más del mismo modelo (`capas`) con sus propios estados
- Tests del frontend, con Vitest para los componentes y Playwright para el flujo completo (Playwright ya lo he usado a mano para las capturas)
- Migraciones con Alembic en vez de crear la tabla al arrancar
- Cachear las respuestas del Catastro para no repetir consultas de zonas ya pedidas
