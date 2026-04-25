# Scraper de resenas de Google Maps

## Objetivo

Este proyecto sirve para extraer resenas de tiendas a partir del CSV base `tiendas_neksus_por_localidad.csv`.

La idea final del proyecto es:

- recorrer las tiendas una a una
- abrir la vista de resenas de Google Maps
- extraer los datos utiles para analisis
- guardar el resultado en un CSV final

El foco del scraping no es navegar por perfiles de `Local Guide`, sino sacar la informacion util de cada resena:

- autor
- si ese autor tiene una o mas resenas
- estrellas
- fecha de la resena
- texto completo visible de la resena
- si el propietario respondio o no
- texto de la respuesta del propietario
- total de resenas de la ficha
- media de Google de la tienda

## Estado actual

En la carpeta se ha dejado solo lo necesario:

- `scrape_reviews.js`
- `tiendas_neksus_por_localidad.csv`
- `tiendas_granada.csv`
- `package.json`
- `package-lock.json`
- `node_modules/`

## Lo que se ha hecho

Durante el trabajo se hicieron estos cambios importantes:

1. Se limpio el proyecto para quedarnos solo con el CSV base, el script y el CSV generado.
2. Se dejo de depender de la vista limitada normal de Google Maps.
3. Se construyo la URL directa de resenas para entrar en la vista correcta.
4. Se anadio click al acceso de `mas resenas` cuando hace falta.
5. Se evito navegar a perfiles de `Local Guide` para no cargar el equipo ni perder tiempo.
6. Se dejo el navegador en `headless` por defecto para que no abra ventanas en pantalla.
7. Se cambio la ejecucion para trabajar con una sesion corta por tienda.
8. Se anadio guardado incremental del CSV para no perder avance si una tienda falla.
9. Se filtro por marcas permitidas y se bloqueo `Radiokable`.
10. Se simplifico `author_meta` para que solo guarde lo util.

## Marcas permitidas

El script acepta fichas relacionadas con estas marcas:

- `neksus`
- `masorange`
- `mas orange`
- `orange`
- `jazztel`
- `yoigo`
- `masmovil`
- `mas movil`

Marca bloqueada:

- `radiokable`

## Como funciona el script

Resumen del flujo actual:

1. Lee `tiendas_neksus_por_localidad.csv`.
2. Filtra por provincia, ciudad, `start` y `limit` si se indican.
3. Busca la ficha de Google Maps de la tienda.
4. Intenta abrir directamente la vista de resenas.
5. Hace scroll sobre el panel de resenas.
6. Expande los botones de `ver mas` cuando aparecen.
7. Extrae las resenas visibles y sus campos utiles.
8. Guarda el resultado en el CSV de salida.

## Dependencias

El proyecto usa:

- `playwright`
- `csv-parse`
- `csv-stringify`

## Ejecucion

Instalacion:

```bash
npm install
```

Ejecutar una prueba de una sola tienda:

```bash
node scrape_reviews.js --province=Granada --city=Atarfe --limit=1 --output=validacion_atarfe.csv
```

Ejecutar todas las tiendas de Granada:

```bash
node scrape_reviews.js --province=Granada --limit=0 --output=tiendas_granada.csv
```

## Parametros utiles

El script acepta estos parametros:

- `--input`
- `--output`
- `--province`
- `--city`
- `--start`
- `--limit`
- `--headless`
- `--slowMo`
- `--waitMs`
- `--maxScrolls`
- `--browserChannel`
- `--profileDir`
- `--debugReviewText`

Valores importantes del estado actual:

- `headless=true` por defecto
- `browserChannel=msedge`

## Columnas del CSV final

El CSV generado usa estas columnas:

- `tienda`
- `direccion_tienda`
- `localidad_tienda`
- `provincia_tienda`
- `total_reviews`
- `google_average_rating`
- `estado_extraccion`
- `error_extraccion`
- `author`
- `author_meta`
- `author_has_more_reviews`
- `rating`
- `review_date`
- `review_text`
- `owner_response_text`
- `has_owner_response`

## Significado de las columnas clave

- `author`: nombre del cliente que deja la resena.
- `author_meta`: numero resumido de resenas del autor, por ejemplo `1 resena` o `20 resenas`.
- `author_has_more_reviews`: `true` o `false` segun si ese autor tiene mas de una resena.
- `rating`: estrellas de esa resena concreta.
- `review_date`: fecha visible de Google, por ejemplo `Hace 2 meses`.
- `review_text`: texto visible completo que entrega Google Maps para esa resena.
- `owner_response_text`: texto visible de la respuesta del propietario.
- `has_owner_response`: `true` o `false`.
- `total_reviews`: total detectado en la ficha de Google.
- `google_average_rating`: media global de Google para esa tienda.

## Resultado actual de Granada

Archivo generado:

- `tiendas_granada.csv`

Estado por tienda a fecha `2026-04-21`:

| Localidad | Direccion | Total Google | Filas extraidas | Faltan | Estado |
| --- | --- | ---: | ---: | ---: | --- |
| Almunecar | Avenida de La Cala 3, 18690, Almunecar | 1039 | 648 | 391 | ok |
| Atarfe | Calle Doctor Jimenez Rueda 1, 18230, Atarfe | 42 | 42 | 0 | ok |
| Baza | Av. Jose de Mora, 19, 18800 Baza, Granada | 0 | 1 | -1 | no_reviews |
| Granada | Avenida Dilar 20, 18007, Granada | 507 | 499 | 8 | ok |
| Granada | Avenida Juan Pablo II 88, 18013, Granada | 397 | 396 | 1 | ok |
| Granada | Calle Alhamar 9, 18005, Granada | 158 | 158 | 0 | ok |
| Granada | Calle Sagrada Familia 20, 18015, Granada | 339 | 339 | 0 | ok |
| Granada | Calle San Juan de Dios 35, 18001, Granada | 305 | 305 | 0 | ok |
| Granada | Camino de Ronda 164, 18003, Granada | 51 | 51 | 0 | ok |
| Granada | Carretera de La Sierra 52, 18008, Granada | 204 | 204 | 0 | ok |
| Guadix | Avenida Medina Olmos 25, 18500, Guadix | 47 | 47 | 0 | ok |
| Loja | Avenida de Los Angeles 4, 18300, Loja | 147 | 147 | 0 | ok |
| Maracena | Calle Encrucijada 11, 18200, Maracena | 184 | 183 | 1 | ok |
| Motril | Callejon del Teatro 2, 18600, Motril | 209 | 209 | 0 | ok |
| Santa Fe | Calle Cristobal Colon 3, 18320, Santa Fe | 429 | 314 | 115 | ok |

## Limitaciones que siguen abiertas

Hay una limitacion importante con Google Maps:

- en fichas con muchisimas resenas, Google virtualiza la lista y no siempre deja todas las tarjetas cargadas de forma estable
- por eso algunas tiendas grandes no llegan aun al `total_reviews` visible en Google

Tiendas que siguen incompletas:

- Almunecar
- Santa Fe
- Avenida Dilar
- Avenida Juan Pablo II
- Maracena

Otra limitacion conocida:

- en algunas resenas o respuestas, Google ya devuelve el texto visible truncado con `...` o `…`
- en esos casos el script guarda el texto visible que ofrece Google, pero no siempre existe un nodo adicional con mas contenido

## Recomendacion para el siguiente paso

En vez de rehacer toda Granada, lo recomendable es:

1. atacar solo las tiendas incompletas
2. probar una estrategia especial para listas gigantes
3. fusionar luego esas tiendas dentro de `tiendas_granada.csv`

## Archivo principal a tocar

Si se quiere seguir afinando el scraper, el archivo principal es:

- `scrape_reviews.js`

