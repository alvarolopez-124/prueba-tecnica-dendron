# Rejillas de transformación

`es_ign_SPED2ETV2.tif`: rejilla NTv2 oficial del Instituto Geográfico Nacional
para pasar de ED50 (EPSG:4230) a ETRS89 (EPSG:4258) en la península y Baleares
(precisión ~0,2 m). Fuente: © Instituto Geográfico Nacional (https://www.ign.es),
distribuida por el proyecto PROJ en https://cdn.proj.org/es_ign_SPED2ETV2.tif,
licencia CC BY 4.0.

SHA-256: `61896f5d74bdc7c1d5850839ae743b08e19f9a627e8febb4ac93353ded835961`
(coincide con el publicado en https://cdn.proj.org/files.geojson).

Se incluye en el repositorio para que los cálculos no dependan de tener
Internet: sin ella, PROJ elige por defecto la transformación de Francia,
que desplaza las fincas de la prueba unos 7 m.
