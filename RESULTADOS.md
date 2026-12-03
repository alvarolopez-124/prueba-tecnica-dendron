# Parte A: resultados

Las respuestas están en [resultados.json](resultados.json). Para generarlas otra vez:

```bash
cd backend
.venv/Scripts/python -m app.parte_a --verificar     # en Windows
.venv/bin/python -m app.parte_a --verificar         # en Linux o macOS
```

El comando consulta el Catastro real. Con `--verificar` saca además por pantalla todas las comprobaciones que cuento en este documento. Si el Catastro falla, el comando termina con error y no escribe nada, porque prefiero no tener fichero a tener uno con datos a medias.

También hay un test (`backend/tests/test_parte_a.py`) que repite el cálculo sin conexión, con respuestas reales del Catastro que guardé, y comprueba que el JSON tiene exactamente el formato del enunciado.

## Cómo lo he calculado

Las cuatro preguntas siguen los mismos pasos:

1. Primero valido la entrada. Si falta el sistema de coordenadas o la geometría no es válida, la rechazo sin intentar arreglarla.
2. Paso la geometría a ETRS89 en grados (EPSG:4258). Para ED50 uso la rejilla oficial del IGN (`SPED2ETV2`, con una precisión de unos 0,2 m), que va incluida en el repositorio. Además le indico a PROJ la zona donde está la finca, para que la transformación elegida no dependa de cómo esté instalado.
3. Mido las superficies en metros, en ETRS89 / UTM del huso donde cae cada geometría (del 28 al 31). Como control, calculo también la superficie geodésica, directamente sobre el elipsoide.
4. Pido al Catastro las parcelas del rectángulo que envuelve la finca y recorto cada una con el polígono exacto de la finca. El recorte lo hago en el UTM de la finca, así que finca, recortes y parcelas se miden en el mismo plano.

Redondeo las hectáreas a 4 decimales (1 m²), los porcentajes a 2 y los m² a 2.

## 1. Superficie de la finca

La finca mide **13,6001 ha** (136 000,60 m² en ETRS89 / UTM 30).

Lo he comprobado por varios caminos:

| Cálculo | m² |
|---|---:|
| A mano, sobre las coordenadas ED50: 450 × 200 + 230 × 200 | 136 000,00 |
| Shapely sobre las coordenadas ED50 originales | 136 000,00 |
| ETRS89 / UTM 30, después de la rejilla del IGN (el que entrego) | 136 000,60 |
| Geodésica, sobre el elipsoide | 136 089,14 |

- **ED50 frente a ETRS89.** Los 0,6 m² de diferencia salen de que la rejilla no mueve la finca en bloque, sino que la deforma muy ligeramente.
- **UTM frente a geodésica.** La diferencia de 88 m² (un 0,065 %) es la deformación propia de UTM, porque la finca está a unos 78 km del meridiano central del huso. Son los «resultados casi iguales» de los que habla el enunciado.
- **Por qué entrego el valor UTM.** Es el criterio que parece seguir el Catastro (lo explico en la pregunta 3) y es el mismo plano en el que calculo los porcentajes de la pregunta 2.

## 2. Parcelas que ocupa la finca

La consulta por rectángulo devuelve 22 parcelas, pero solo 14 tienen superficie dentro de la finca.

| Referencia | ha dentro | % de la finca | % de la parcela |
|---|---:|---:|---:|
| 16255A50900041 | 2,7651 | 20,33 | 56,26 |
| 16255A50900027 | 1,9451 | 14,30 | 39,70 |
| 16255A50909011 | 1,6971 | 12,48 | 17,39 |
| 16255A50900048 | 1,4590 | 10,73 | 99,64 |
| 16255A50900049 | 1,3255 | 9,75 | 92,09 |
| 16255A50900043 | 1,3144 | 9,67 | 100,00 |
| 16255A50900026 | 1,0920 | 8,03 | 52,12 |
| 16255A50900042 | 0,6885 | 5,06 | 100,00 |
| 16255A50900050 | 0,5919 | 4,35 | 36,18 |
| 16255A50900025 | 0,3674 | 2,70 | 13,53 |
| 16255A50909015 | 0,2984 | 2,19 | 11,19 |
| 16255A50900051 | 0,0209 | 0,15 | 1,02 |
| 16255A51000079 | 0,0183 | 0,13 | 1,77 |
| 16255A51000080 | 0,0163 | 0,12 | 0,79 |
| Total | 13,5999 | 99,99 | |

De las 8 parcelas que no salen:

- **3 están en el hueco de la L** (la 28, la 29 y la 1011 del polígono 509). Caen dentro del rectángulo de la finca, pero no la tocan. Es justo el caso que avisa el enunciado: si no recortara con el polígono exacto, se colarían unas 2,7 ha que no son de la finca.
- **Las otras 5 ni siquiera tocan ese rectángulo**, y alguna está a 80 o 100 m. Llegan porque amplío la consulta unos 10 m por seguridad y porque, por lo que he visto, el Catastro filtra por el rectángulo de cada parcela y no por su forma real.

### ¿Cuadra con la pregunta 1?

Sí. Sin redondear, las 14 partes suman 136 000,6037 m², exactamente lo que mide la finca. Para asegurarme de que no era casualidad comprobé dos cosas más:

- La unión de las partes mide lo mismo que su suma, así que no hay solapes entre parcelas.
- La parte de la finca que no cae en ninguna parcela es 0 m².

El total de la tabla se queda en 13,5999 ha y 99,99 % solo porque cada fila se redondea por separado.

Detalles a tener en cuenta:

- **Las parcelas 9011 y 9015.** En el Catastro rústico, las parcelas «9xxx» suelen ser caminos, arroyos u otro dominio público. Entre las dos ocupan casi el 15 % de la finca. Las incluyo porque son parcelas catastrales reales que la finca pisa.
- **Las tres más pequeñas.** Tienen entre 160 y 210 m² y son franjas reales a lo largo del borde de la finca, que es un rectángulo trazado a mano y no sigue los lindes. No son errores de redondeo: para descartar ruido uso un umbral de 0,01 m².
- **El % de la parcela.** Lo calculo con la superficie geométrica de la parcela, medida en el mismo plano que el recorte. Así una parcela que queda entera dentro da exactamente 100 %. Con el `areaValue` del Catastro los valores apenas cambian (como mucho 0,04 puntos), pero una parcela entera saldría al 100,03 %, que no tiene sentido.

### Otras comprobaciones

- **Recalcular por otro camino.** Rehice los recortes en grados y medí cada trozo sobre el elipsoide. Salen las mismas 14 parcelas y la diferencia máxima es del 0,15 %, siempre en el mismo sentido: es la deformación de UTM, no un error del recorte.
- **No cambiar de ED50 a ETRS89** (el error del que avisa el enunciado). La finca se desplaza unos 235 m: salen 16 parcelas, 10 que no son y 8 que faltan, y quedan **7,9 ha mal asignadas**.
- **Comparar a ojo con el mapa oficial del Catastro.** En la interfaz se pueden superponer los lindes del WMS del Catastro sobre la ortofoto. Es una fuente independiente de mi cálculo, y sus lindes coinciden con los bordes de mis recortes: los números 41, 42, 43, 48, 49 y 50 caen en su sitio, y la 28, la 29 y la 1011 quedan en el hueco de la L.
- **Usar PROJ sin la rejilla del IGN.** La finca se desplaza 0,18 m. Salen las mismas 14 parcelas, pero se reparten de otra manera unos 70 m². Con esta finca la rejilla no cambia la respuesta, pero es la transformación oficial y con otras fincas sí podría cambiarla.

## 3. Lugo y Tenerife: superficie calculada frente a la del Catastro

| Parcela | Huso | Catastro (`areaValue`) | Calculada, en el UTM de su huso | Geodésica | Calculada en UTM 30 (mal) |
|---|---|---:|---:|---:|---:|
| 27023A14100219 (Lugo) | 29 | 18 409 | 18 412,72 (+0,02 %) | 18 421,70 (+0,07 %) | 18 471,43 (+0,34 %) |
| 38043A01700438 (Tenerife) | 28 | 1 944 084 | 1 944 105,31 (+0,001 %) | 1 944 766,11 (+0,035 %) | 2 027 764,65 (+4,3 %) |

En `resultados.json` entrego la cuarta columna.

**Por qué no coinciden del todo:**

- **Lo que más pesa es el huso.** Lugo está en el huso 29 y Tenerife en el 28. Si las mido en el huso 30, el de la península central, la deformación crece cuanto más lejos está la parcela de su meridiano central. En Lugo el error es del 0,34 %, y en Tenerife, que está a unos 13 grados, se dispara al 4,3 %. Por eso elijo el huso para cada geometría y no lo dejo fijo en el 30.
- **El resto de la diferencia es pequeño**, y tiene dos explicaciones que encajan con los datos:
  - El Catastro publica los vértices con 6 decimales (más o menos 0,1 m), así que trabajo con una versión redondeada de su geometría.
  - `areaValue` es un número entero calculado con su cartografía original.
- **El Catastro parece medir en UTM y no sobre el elipsoide.** En las dos parcelas, el cálculo en UTM se acerca mucho más a su cifra que el geodésico: en Tenerife la diferencia es de 21 m² frente a 682 m².

## 4. La finca dudosa: ¿la aceptaría?

No. Tiene dos problemas, y bastaría con cualquiera de ellos:

1. **No dice en qué sistema de coordenadas está.** Los números parecen ED50 / UTM 30, pero si fueran ETRS89 / UTM 30 la finca caería unos 235 m más allá, encima de otras parcelas. Elegir uno sería inventarme el dato.
2. **La geometría no es válida.** Los vértices dibujan una pajarita, y el límite se cruza consigo mismo en el punto (578150, 4456150).

Tampoco intento repararla, porque no hay una superficie «buena» que recuperar. Según cómo se arregle, sale una cosa distinta:

| Cómo se interpreta | Superficie |
|---|---:|
| Fórmula del área tal cual (los dos triángulos se anulan) | 0 ha |
| `buffer(0)`, un arreglo muy habitual | 2,25 ha |
| `make_valid` (dos triángulos) | 4,50 ha |
| El cuadrado que la envuelve (a lo mejor era lo que querían) | 9,00 ha |

Lo sensato es devolvérsela a quien la mandó y pedirle el sistema de coordenadas y el límite bien dibujado. En `resultados.json` queda como `"aceptada": false`, con `"superficie_ha": null` y el motivo explicado sin tecnicismos. La API hace la misma validación y responde con ese mismo mensaje.
