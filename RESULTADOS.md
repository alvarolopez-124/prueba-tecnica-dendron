# Parte A: resultados

Las respuestas están en [`resultados.json`](resultados.json) y las genera este comando, que consulta el Catastro real:

```bash
cd backend
.venv/Scripts/python -m app.parte_a --verificar     # Windows
.venv/bin/python -m app.parte_a --verificar         # Linux / macOS
```

Sin `--verificar` solo escribe el fichero. Con `--verificar` imprime además las comprobaciones de este documento. Si el Catastro falla, el comando termina con error y **no** escribe `resultados.json`, porque un fichero con datos a medias sería peor que no tener ninguno. El test `tests/test_parte_a.py` repite el cálculo sin red, con respuestas reales del Catastro guardadas, y comprueba que el formato es exactamente el que pide el enunciado.

## Método común

1. **Validar la entrada.** Una finca sin sistema de coordenadas (CRS) o con una geometría no válida se rechaza. No se repara nada.
2. **Pasar a ETRS89 geográfico (EPSG:4258).** Desde ED50 se usa la **rejilla oficial del IGN** (NTv2 `SPED2ETV2`, precisión ~0,2 m), incluida en el repositorio. A PROJ se le indica la zona de la finca (`area_of_interest`) para que la elección de la transformación sea explícita y no dependa de la instalación.
3. **Calcular superficies en metros, en ETRS89 / UTM del huso donde cae el centroide** (EPSG:25828 a 25831). Como control independiente se calcula también la superficie geodésica sobre el elipsoide GRS80.
4. **Cruzar con el Catastro.** Se piden las parcelas del rectángulo envolvente (en orden latitud, longitud) y **cada una se recorta con el polígono exacto de la finca** en el UTM de la finca. Así todas las superficies se miden en el mismo plano y los porcentajes son coherentes entre sí.

Redondeo: hectáreas con 4 decimales (1 m²), porcentajes con 2 y m² con 2.

---

## 1. Superficie de la finca

**13,6001 ha** (136 000,60 m², en ETRS89 / UTM 30).

| Cálculo | m² |
|---|---:|
| Cuenta a mano en ED50 / UTM 30: 450 × 200 + 230 × 200 | 136 000,00 |
| Shapely sobre las coordenadas ED50 originales | 136 000,00 |
| **ETRS89 / UTM 30 tras la rejilla del IGN (valor entregado)** | **136 000,60** |
| Geodésica (elipsoide GRS80) | 136 089,14 |

- **ED50 frente a ETRS89:** los 0,6 m² de diferencia se deben a que la rejilla del IGN no es un desplazamiento rígido, sino que deforma ligeramente la geometría.
- **UTM frente a geodésica:** los 88 m² (0,065 %) corresponden al factor de escala de UTM a unos 78 km del meridiano central del huso. Son los «resultados casi iguales» que menciona el enunciado.
- **Por qué se entrega el valor UTM:** es el criterio que sigue el Catastro (ver pregunta 3), y así los porcentajes de la pregunta 2 se calculan en el mismo plano.

## 2. Parcelas que ocupa la finca

La consulta por rectángulo devuelve **22 parcelas**, pero solo **14** tienen superficie dentro de la finca. De las otras 8:

- **3 caen en el hueco de la «L»** (28, 29 y 1011 del polígono 509). Están dentro del rectángulo envolvente de la finca y tienen entre 0,76 y 1,07 ha dentro de ese rectángulo, pero ninguna superficie dentro de la finca. Son el caso que avisa el enunciado: sin recortar con el polígono exacto, se contarían unas 2,7 ha de más.
- **5 ni siquiera tocan el rectángulo envolvente** de la finca: algunas quedan a 80 o 100 m. Las devuelve el Catastro porque la consulta lleva un margen de seguridad de unos 10 m y porque, por lo que se observa, el servicio filtra por el rectángulo de cada parcela y no por su forma exacta.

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
| **Total** | **13,5999** | **99,99** | — |

### ¿Cuadra la suma con la pregunta 1?

**Sí.** Sin redondear, las 14 partes comunes suman **136 000,6037 m²**, exactamente la superficie de la finca. La comprobación 2 de `--verificar` muestra además lo siguiente:

- La **unión** de las partes comunes mide lo mismo que su suma, así que no hay solapes entre parcelas.
- La parte de la finca que **no cae en ninguna parcela** mide 0,0000 m².

El total de la tabla (13,5999 ha y 99,99 %) se queda 0,0002 ha y 0,01 % por debajo solo porque cada fila se redondea por separado.

Detalles a tener en cuenta:

- **Las parcelas 9011 y 9015** (polígono 509) son parcelas «9xxx», que en el Catastro rústico suelen ser caminos, arroyos u otro dominio público. Ocupan el 14,7 % de la finca. Se incluyen porque son parcelas catastrales reales que la finca pisa.
- **Las tres últimas parcelas** (0,02 ha cada una, entre 160 y 210 m²) son franjas reales a lo largo del borde de la finca, que es un rectángulo trazado a mano y no sigue los lindes. No son ruido numérico: el umbral que descarta el ruido de bordes que solo se tocan es de 0,01 m².
- **% de la parcela** se calcula con la superficie geométrica de la parcela entera, medida en el mismo plano que la parte común. Así, una parcela que queda entera dentro da exactamente 100 %. Con `areaValue` del Catastro los valores cambian como mucho 0,04 puntos y una parcela saldría al 100,03 % (comprobación 4).

### Comprobaciones independientes

| Comprobación | Resultado |
|---|---|
| Partes comunes recalculadas por vía **geodésica**, recortando en grados en lugar de en UTM | Mismas 14 parcelas. Diferencia máxima del 0,15 %, siempre en el mismo sentido: es el factor de escala de UTM. |
| ED50 tratado como si fuera ETRS89, **sin cambiar de sistema** (el error del que avisa el enunciado) | El primer vértice se desplaza unos 235 m: 16 parcelas, **7,9 ha mal asignadas**, 10 parcelas que no son y 8 que faltan. |
| Sin la rejilla del IGN (transformación de 7 parámetros, ~1,5 m) | Desplazamiento de 0,18 m. Mismas 14 parcelas, con 0,007 ha (~70 m²) repartidas de otra manera. |

La segunda fila confirma que el cambio de sistema es imprescindible. La tercera muestra que la rejilla aporta precisión, aunque con esta finca no cambiaría la lista de parcelas.

## 3. Otras parcelas: superficie calculada frente a `areaValue`

| Parcela | Huso | `areaValue` | **Calculada (UTM de su huso)** | Geodésica | Calculada mal, en UTM 30 |
|---|---|---:|---:|---:|---:|
| 27023A14100219 (Lugo) | 29 | 18 409 | **18 412,72** (+0,02 %) | 18 421,70 (+0,07 %) | 18 471,43 (+0,34 %) |
| 38043A01700438 (Tenerife) | 28 | 1 944 084 | **1 944 105,31** (+0,001 %) | 1 944 766,11 (+0,035 %) | 2 027 764,65 (**+4,3 %**) |

En `resultados.json` se entrega la columna en negrita.

**Por qué hay diferencia:**

- **La diferencia importante es el huso.** Lugo está en el huso 29 y Tenerife en el 28. Si se calculan en el huso 30 (el de la península central), la deformación de la proyección crece con la distancia al meridiano central del huso: +0,34 % en Lugo y +4,3 % en Tenerife, que está a unos 13° de ese meridiano. Por eso el huso se elige para cada geometría y no se fija en el 30.
- **El resto de la diferencia es pequeña y tiene dos causas compatibles con los datos:**
  - El Catastro publica los vértices con **6 decimales de grado** (unos 0,1 m), así que la geometría que recibimos es una versión redondeada de la suya.
  - `areaValue` es un **número entero** de m², calculado con su cartografía original.
- **El Catastro parece medir en UTM y no sobre el elipsoide.** En las dos parcelas, el cálculo en UTM de su huso se acerca a `areaValue` mucho más que el geodésico: 21 m² frente a 682 m² en Tenerife. Es otra razón para entregar la superficie en UTM.

## 4. La finca dudosa: ¿se acepta?

**No.** Tiene dos problemas, y cualquiera de ellos basta para rechazarla:

1. **No indica el sistema de coordenadas.** Los números parecen ED50 / UTM 30, pero con ETRS89 / UTM 30 la finca caería unos 235 m más allá, sobre otras parcelas. Suponer uno sería inventarse el dato.
2. **La geometría no es válida.** Sus vértices dibujan una «pajarita» y el límite se cruza consigo mismo en (578150, 4456150).

No se repara porque **no hay una superficie «correcta» que recuperar**: cada método de reparación da un resultado distinto.

| Interpretación | Superficie |
|---|---:|
| Fórmula del área aplicada tal cual (los dos triángulos se anulan) | 0 ha |
| `buffer(0)`, una reparación habitual | 2,25 ha |
| `make_valid` (dos triángulos) | 4,50 ha |
| Cuadrado envolvente (quizá era lo que se quería) | 9,00 ha |

Lo correcto es devolverla a quien la envió y pedirle el sistema de coordenadas y el límite bien dibujado. Así queda en `resultados.json`: `"aceptada": false`, `"superficie_ha": null` y el motivo explicado para alguien que no es informático. La API aplica la misma validación y responde 422 con ese mensaje.
