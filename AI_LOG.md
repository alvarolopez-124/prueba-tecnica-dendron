# Uso de la IA

## Qué he usado

Solo Claude Code (modelo Claude Opus 5.5) dentro de Visual Studio Code

## Para qué

Lo he usado como un compañero de programación, avanzando por fases:

- Leer el enunciado y montar el plan: la estructura del repo, el orden de las fases y los puntos delicados (ED50, orden latitud/longitud, huso de cada parcela, recorte con el polígono exacto, estados del Catastro)
- Explorar el servicio del Catastro antes de escribir código. Pedimos respuestas reales (una zona vacía, una referencia mal escrita, un rectángulo enorme) para programar contra datos de verdad y no contra lo que suponíamos. Esas respuestas son hoy los datos de prueba de los tests
- Escribir el código y los tests del cálculo, el cliente del Catastro, la API y el frontend
- Comprobar los resultados por caminos independientes: la cuenta a mano, el recálculo geodésico, la suma frente a la unión de los recortes y la comparación a ojo con los lindes oficiales del Catastro
- Revisar el frontend con capturas reales en el navegador (Playwright con Edge) y no solo mirando que compilaba
- Redactar la documentación

## Cómo he trabajado con ella

Desde el principio marqué yo la forma de trabajar: todo en local, paso a paso y por fases. Ninguna fase empezaba sin mi visto bueno. La IA me proponía el plan y cómo montar cada parte, y yo decidía la arquitectura antes de que se escribiera el código: qué piezas iba a tener el proyecto (cálculo en Python, API, base de datos y frontend), con qué tecnologías y en qué orden. Cuando algo no me convencía lo cambiaba antes de seguir.

Las decisiones de fondo las tomé yo, por ejemplo:
- hacer la API en Python con FastAPI y no en Node, para que use directamente el mismo código del cálculo
- montarlo por capas separadas: el cálculo por un lado, el cliente del Catastro por otro, la API encima y el frontend aparte
- no meter el análisis en segundo plano para no arriesgar el contrato de la API
- cómo tenía que quedar la documentación
- firmar los commits con `Co-Authored-By` para que el uso de la IA se vea también en el historial

Al acabar cada fase revisaba lo que se había hecho y los resultados antes de dar paso a la siguiente. Dentro de una fase, si la IA veía un problema (como el puerto de la base de datos o los colores repetidos del mapa) lo arreglaba y me lo explicaba, y yo decidía si se quedaba así.

Lo que tocaba mi máquina y mis cuentas también lo llevé yo: el correo de los commits (el personal, no el del trabajo), Docker y la autenticación en GitHub.

## Cuándo se equivocó y cómo me di cuenta

Lo que más me ha servido es no dar nada por bueno sin una comprobación que no dependa del propio cálculo. Casi todos los errores salieron así

### 1. Una explicación técnica falsa que llegó a un commit

Investigando la transformación de ED50 a ETRS89, la IA listó las transformaciones que tiene PROJ y la primera de la lista era la de Francia. De ahí me sacó, y me lo contó como un hallazgo, que «PROJ usa por defecto la transformación de Francia y desplaza la finca unos 7 metros». Lo dejó escrito en un comentario del código, en el nombre de un test y en el mensaje de un commit.

Era falso. Eso era solo el orden de una lista, lo que usa cualquier código normal (`Transformer.from_crs`) elige en cada punto la transformación válida para esa zona.

Cómo me di cuenta: en la Parte A metimos una comprobación que calculaba la finca con esa supuesta transformación «de Francia» y la diferencia salió de 0 hectáreas. Si de verdad moviera la finca 7 metros algo tendría que haber cambiado. Lo investigamos y el desplazamiento real sin la rejilla es de unos 0,2 m.

Qué hice? la decisión de usar la rejilla del IGN seguía siendo buena pero el motivo estaba mal. Lo corregí en un commit aparte (`fix(geo): corrige el motivo documentado de la rejilla del IGN`) que explica el error, en vez de reescribir el historial.

A partir de ahí cualquier explicación de la IA la quería con una prueba detrás, por muy convincente que sonara.

### 2. Una afirmación sobre los datos que nadie había comprobado

En RESULTADOS.md la IA escribió que las 8 parcelas que devuelve el Catastro pero no tocan la finca «caen sobre todo en el hueco de la L». Sonaba razonable pero no estaba comprobado.

Esta vez lo pilló la propia IA repasando el documento antes del commit, lo marcó como algo sin verificar y lo miró con los datos. Solo 3 estaban en el hueco de la L. Las otras 5 ni siquiera tocaban el rectángulo de la finca y alguna quedaba a 100 metros, llegan porque el Catastro filtra por el rectángulo de cada parcela y no por su forma real.

Se corrigió antes de llegar al repo y la versión buena encima explica mejor por qué hay que recortar con el polígono exacto.

### 3. Un error de redondeo que solo vio un test

Para no saturar al Catastro las fincas grandes se consultan en trozos de 0,01 grados. La IA calculó cuántos trozos hacían falta con `ceil(ancho / 0.01)`, pero `0.02 / 0.01` da `2.0000000000000018` en coma flotante y ese redondeo añadía un trozo de más. El resultado salía bien, solo que con peticiones de sobra.

Lo pilló un test que contaba las peticiones, esperaba 6 y llegaron 8.

### 4. Un test que llamaba a una función que no existe

En uno de los primeros tests del cruce la IA usó `geo.aplicar_lineal`, una función que no existía en el código. Lo vimos repasando el test antes de ejecutarlo y se cambió por `shapely.affinity`.

### 5. Fallos que solo se veían mirando la pantalla

- Colores repetidos en el mapa. La paleta tenía 10 colores y Los Pinarejos ocupa 14 parcelas, así que dos salían del mismo azul. Compilaba y los tests pasaban, solo se veía en la captura
- Fincas que no se distinguían en la lista. Dos fincas con el mismo nombre salían iguales, ahora se muestra su número

### 6. Detalles menores

- Un mensaje de error poco claro. Con la latitud y la longitud al revés la finca se rechazaba con un mensaje genérico en vez del que explica el problema. Lo cazó un test
- Un comentario que no era verdad. En los tests ponía que con las coordenadas al revés la finca acababa «en el océano Índico». En realidad cae en la costa de Kenia. Es una tontería, pero es otro ejemplo de algo que suena bien y nadie había comprobado

### 7. Probar en un entorno que no se parecía al de los revisores

La IA probaba la aplicación con un navegador automático recién abierto y todo salía bien. Cuando la abrí yo con mi navegador de siempre empezaron a salir cosas:

- La página ni cargaba, nginx devolvía «400 Request Header Or Cookie Too Large». Las cookies de localhost no distinguen puerto y el navegador mandaba las de otras apps que tengo en local, que se pasaban del límite. En modo desarrollo pasaba lo mismo con Vite (431)
- Al dar de alta salía «No hay conexión con el servidor» y en los logs la petición ni había llegado. Resultó que cada vez que se lanzaba el script de arranque Docker recreaba la API y la web aunque no hubiera cambios (BuildKit mete una marca de tiempo en cada imagen) y la petición se cortaba a medias. Le pedí que no lo diera por cerrado hasta entender por qué pasaba y lo encontró reproduciéndolo

Con eso arreglado me quedaba la duda de si a los revisores les arrancaría a la primera, así que le pedí que lo probara como lo harían ellos, clonando el repo desde GitHub en una carpeta nueva. Salieron dos más:

- Con Docker Desktop cerrado el script de PowerShell soltaba un error en rojo que no se entendía en vez del aviso que tenía preparado
- Al simular la caída del Catastro como explico en el README la API se reinicia, a veces cambia de IP dentro de Docker y la web seguía buscándola en la antigua (502)

Todo está arreglado y cada fallo se reprodujo antes de darlo por bueno. La prueba de punta a punta ahora va con unos 30 KB de cookies, en Docker y en desarrollo, relanzando el script con la página abierta y desde un clon limpio.

Para mí este es el caso que más enseña. Los tests pasaban todos, pero los revisores van a usar su propio ordenador y su navegador de diario y ahí es donde se veían los fallos.

## Lo que no he delegado

- Las cifras de la Parte A no las doy por buenas solo porque salgan del código, cada una está comprobada por un segundo camino como cuento en RESULTADOS.md
- El mapa con los lindes oficiales del Catastro ha sido la comprobación que más me ha convencido: es una fuente que no tiene nada que ver con mi cálculo y los recortes coinciden con ella
- Lo que toca cuentas y redes. La IA vio a tiempo que el puerto 5432 de mi equipo lo tenía ocupado un túnel SSH de Xshell, con la configuración por defecto la API se habría conectado a una base de datos que no era la suya. Lo resolvimos cambiando el puerto, sin tocar el túnel
- La autenticación en GitHub. La IA me avisó de que la ventana de autorización pedía acceso a la cuenta del trabajo, y antes de que yo autorizara comprobó que el aviso de «acceso desde Francia» coincidía con la IP pública de mi propio equipo
