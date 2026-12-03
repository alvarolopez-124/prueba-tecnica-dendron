# Uso de la IA

## Qué he usado

Solo **Claude Code** (modelo Claude Opus), dentro de VS Code. No he usado Copilot, ChatGPT ni otras herramientas.

## Para qué

Lo he usado como un compañero de programación con el que avanzaba por fases:

- **Leer el enunciado y plantear el plan:** la estructura del repositorio, el orden de las fases y los puntos delicados (ED50, orden latitud/longitud, huso de cada parcela, recorte con el polígono exacto, estados del Catastro).
- **Explorar el servicio del Catastro antes de escribir el código:** pedimos respuestas reales (una zona vacía, una referencia mal escrita, un rectángulo enorme) para programar contra datos de verdad y no contra lo que suponíamos. Esas respuestas son hoy los datos de prueba de los tests.
- **Escribir el código y los tests** del cálculo, el cliente del Catastro, la API y el frontend.
- **Comprobar los resultados por caminos independientes:** la cuenta a mano, el recálculo geodésico, la suma frente a la unión de los recortes y la comparación visual con los lindes oficiales del Catastro.
- **Revisar el frontend con capturas reales** en el navegador (con Playwright y Edge), no solo comprobando que compilaba.
- **Redactar la documentación.**

Las decisiones de fondo las tomé yo. Por ejemplo:
- Hacer la API en Python y no en Node.
- No implementar el análisis en segundo plano, para no arriesgar el contrato de la API.
- Que el texto se leyera con naturalidad.
- Firmar los commits con la línea `Co-Authored-By`, para que el uso de la IA quede a la vista también en el historial.

También me encargué de lo que tocaba mi máquina y mis cuentas: el correo de los commits (el personal, no el del trabajo), Docker y la autenticación en GitHub.

## Cuándo se equivocó y cómo me di cuenta

Lo que más me ha servido es no dar nada por bueno sin una comprobación que no dependa del propio cálculo. La mayoría de los errores salieron así.

### 1. Una explicación técnica falsa que llegó a un commit

Al investigar la transformación de ED50 a ETRS89, la IA listó las transformaciones disponibles en PROJ y la primera de la lista era la de Francia. De ahí concluyó, y me lo contó como un hallazgo, que «PROJ usa por defecto la transformación de Francia y desplaza la finca unos 7 metros». Lo dejó escrito en un comentario del código, en el nombre de un test y en el mensaje de un commit.

**Era falso.** Ese era solo el orden de una lista. Lo que usa cualquier código normal (`Transformer.from_crs`) elige en cada punto la transformación válida para esa zona.

**Cómo me di cuenta:** en la Parte A añadimos una comprobación que calculaba la finca con esa supuesta transformación «de Francia», y la diferencia salió de 0 hectáreas. Si de verdad desplazara la finca 7 metros, tendría que haber cambiado algo. Lo investigamos y el desplazamiento real sin la rejilla es de unos 0,2 m.

**Qué hice:** la decisión de usar la rejilla del IGN seguía siendo buena, pero el motivo estaba mal. Lo corregí en un commit aparte (`fix(geo): corrige el motivo documentado de la rejilla del IGN`), que explica el error, en lugar de reescribir el historial.

**Lo que me llevo:** una explicación que suena muy convincente no es una explicación comprobada.

### 2. Una afirmación sobre los datos que no había comprobado

En RESULTADOS.md la IA escribió que las 8 parcelas que devuelve el Catastro pero que no tocan la finca «caen sobre todo en el hueco de la L». Era razonable, pero no lo había comprobado.

**Cómo se detectó:** al repasar el documento antes del commit, la propia IA lo marcó como «afirmación sin verificar» y lo comprobó con los datos. Solo 3 estaban en el hueco de la L. Las otras 5 ni siquiera tocaban el rectángulo de la finca, y alguna quedaba a 100 metros: llegan porque el Catastro filtra por el rectángulo de cada parcela y no por su forma real.

**Qué hice:** corregí el texto antes de que llegara al repositorio. La versión buena explica mejor por qué hay que recortar con el polígono exacto.

### 3. Un error de redondeo que solo vio un test

Para no saturar al Catastro, las fincas grandes se consultan en trozos de 0,01 grados. La IA calculó el número de trozos con `ceil(ancho / 0.01)`, pero `0.02 / 0.01` da `2.0000000000000018` en coma flotante, y ese redondeo añadía un trozo de más. El resultado salía bien, solo que con peticiones de sobra.

**Cómo me di cuenta:** había un test que contaba las peticiones. Esperaba 6 y llegaron 8.

### 4. Un test que llamaba a una función que no existe

En uno de los primeros tests del cruce, la IA usó `geo.aplicar_lineal`, una función que no existía en el código. Lo vimos al repasar el test antes de ejecutarlo y se cambió por `shapely.affinity`.

### 5. Errores que solo se veían al mirar la pantalla

- **Colores repetidos en el mapa.** La paleta tenía 10 colores y Los Pinarejos ocupa 14 parcelas, así que dos parcelas salían del mismo azul. Compilaba y los tests pasaban; solo se veía en la captura.
- **Fincas indistinguibles en la lista.** Dos fincas con el mismo nombre aparecían iguales. Ahora se muestra su número.

### 6. Detalles menores

- **Un mensaje de error poco claro.** Con la latitud y la longitud al revés, la finca se rechazaba con un mensaje genérico en vez del que explica el problema. Lo cazó un test.
- **Un comentario inexacto.** Un comentario de los tests decía que, con las coordenadas al revés, la finca acababa «en el océano Índico». En realidad cae en la costa de Kenia. Es poca cosa, pero es otro ejemplo de algo que suena bien y no se había comprobado.

## Qué no he delegado

- **Las cifras de la Parte A no las doy por buenas solo porque salgan del código.** Cada una está comprobada por un segundo camino, como se explica en RESULTADOS.md.
- **El mapa con los lindes oficiales del Catastro** ha sido la comprobación más convincente: es una fuente que no tiene nada que ver con mi cálculo, y los recortes coinciden con ella.
- **Lo que toca cuentas y redes.** La IA detectó a tiempo que el puerto 5432 de mi equipo lo ocupaba un túnel SSH de Xshell. Con la configuración por defecto, la API se habría conectado a una base de datos que no era la suya. Lo resolvimos cambiando el puerto, sin tocar el túnel.
- **La autenticación en GitHub.** La IA me avisó de que la ventana de autorización pedía acceso a la cuenta del trabajo, y de que el aviso de «acceso desde Francia» coincidía con la IP pública de mi propio equipo antes de que yo lo autorizara.
