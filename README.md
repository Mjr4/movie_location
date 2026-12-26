# Movie Location API

API REST que responde a dos preguntas: **¿dónde se filmó esta película?** y **¿qué películas se filmaron en este lugar?**

- **Catálogo**: guarda películas (año, directores, géneros, ID de IMDb) y locaciones (ciudad, país, coordenadas).
- **Asociaciones**: une cada película con sus locaciones, con descripción de la escena y notas opcionales.
- **Búsqueda**: filtra películas por título o género, y locaciones por ciudad, país o tipo.
- **Carga masiva**: importa lotes de películas con sus locaciones sin duplicar datos.
- **Acceso**: cualquiera puede leer; para crear, modificar o borrar hace falta una API key.

Es solo el backend: no incluye interfaz web, aunque se puede probar desde el navegador en `/docs`.

## Inicio rápido

Requiere Python 3.10 o superior.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Agrega una API key nueva al .env (lo crea si no existe)
echo "API_KEYS=$(python -c 'import secrets; print(secrets.token_urlsafe(32))')" >> .env

alembic upgrade head
uvicorn app.main:app --reload
```

Abre `http://localhost:8000/docs` para probarla. La base empieza vacía.

## Stack

- **FastAPI** — framework web
- **SQLAlchemy** — ORM
- **SQLite** (por defecto, desarrollo) o **PostgreSQL** (producción) — base de datos
- **Alembic** — migraciones del esquema
- **Pydantic** — validación de datos
- **Uvicorn** — servidor ASGI
- **slowapi** — límite de requests
- **python-dotenv** — configuración por variables de entorno

## Configuración

Se configura con variables de entorno o con un archivo `.env` en la raíz del proyecto (no se sube a git):

| Variable | Default | Descripción |
|----------|---------|-------------|
| `DATABASE_URL` | `sqlite:///./movie_locations.db` | Conexión a la base. Para Postgres: `postgresql://usuario:clave@host:5432/base` |
| `API_KEYS` | vacío | Keys válidas para escribir, separadas por comas |
| `RATE_LIMIT` | `120/minute` | Tope de requests por IP, sumando todas las rutas |

`API_KEYS` es una lista separada por comas de las keys válidas para los endpoints de escritura
(una por cliente permite rotarlas sin downtime). Si no está definida, todas las escrituras
responden `401` (la API falla cerrada). Para generar una key:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

## Migraciones

El esquema de la base lo gestiona [Alembic](https://alembic.sqlalchemy.org/); la app no crea tablas al
arrancar. Antes del primer uso (y después de cada `git pull` con migraciones nuevas):

```bash
alembic upgrade head
```

**Base creada antes de Alembic** (con datos): haz una copia del `.db` y "adóptala" en vez de recrearla.
`stamp` solo marca la versión inicial sin tocar datos; `upgrade` aplica el resto (renombra una constraint):

```bash
cp movie_locations.db movie_locations.db.bak
alembic stamp a442bfbadc16
alembic upgrade head
```

**Cambiar el esquema**: edita `app/models.py`, genera la migración, revísala y aplícala:

```bash
alembic revision --autogenerate -m "descripción del cambio"
alembic upgrade head
```

`alembic check` avisa si los modelos y las migraciones se desincronizaron (también lo verifica un test).
SQLite no soporta la mayoría de `ALTER TABLE`, por eso `alembic/env.py` usa modo `batch` (recrea la tabla).
Conviene darle nombre explícito a las constraints nuevas: una constraint sin nombre no se puede eliminar por nombre.

## Límite de requests

Cada IP tiene un tope de requests para toda la API, sumando todas las rutas (lecturas y escrituras, incluidos
los intentos con key inválida). La documentación (`/docs`, `/redoc`, `/openapi.json`) no cuenta.
Al superarlo responde `429` con el header `Retry-After`. Se configura con `RATE_LIMIT` en el `.env`
(formato de [limits](https://limits.readthedocs.io/): `120/minute`, `10/second`, ...; default `120/minute`).

El contador vive en memoria del proceso: si corres varios workers, cada uno cuenta por separado.
La IP del cliente es la última entrada de `X-Forwarded-For`, la que agrega el proxy (ej. Railway); las anteriores
las puede inventar el cliente. Se asume exactamente un proxy delante: sin proxy, el header es falsificable, y con
más de uno (ej. Cloudflare) hay que ajustar `client_ip` en `app/ratelimit.py`.
No uses `--forwarded-allow-ips='*'`: uvicorn tomaría la primera entrada, que controla el cliente.
Esto frena a un cliente abusivo, no reemplaza la protección contra DDoS de red (CDN, proxy, firewall).

## Uso

Con el servidor corriendo (`uvicorn app.main:app --reload`):

- API: `http://localhost:8000`
- Documentación interactiva (Swagger UI): `http://localhost:8000/docs`
- Documentación alternativa (ReDoc): `http://localhost:8000/redoc`

```bash
# Películas cuyo título contiene "inception"
curl "http://localhost:8000/movies/?title=inception"

# Locaciones en Argentina
curl "http://localhost:8000/locations/?country=argentina"

# Dónde se filmó la película 1
curl "http://localhost:8000/movies/1/locations"
```

Para escribir datos, ver [Autenticación](#autenticación).

## Tests

```bash
pip install pytest httpx
python -m pytest
```

`pytest` y `httpx` no están en `requirements.txt` porque producción no los necesita. Los tests de la API usan
una base en memoria: no tocan tus datos.

## Despliegue en Railway

`railway.json` y `railpack.json` definen el arranque: aplica las migraciones y luego inicia uvicorn.
En las variables del servicio hay que definir:

- `DATABASE_URL`: la conexión a Postgres. Sin ella se usa un archivo SQLite dentro del contenedor, que se
  pierde en cada despliegue salvo que haya un volumen.
- `API_KEYS`: sin ella, todas las escrituras responden `401`.

CORS acepta cualquier origen (`allow_origins=["*"]` en `app/main.py`); restríngelo si solo la usará un sitio.

## Estructura del proyecto

```
movie_location/
├── alembic/
│   └── versions/
├── alembic.ini
├── app/
│   ├── routers/
│   │   ├── movies.py
│   │   ├── locations.py
│   │   ├── movie_locations.py
│   │   └── imports.py
│   ├── main.py          # app, CORS y manejo de errores
│   ├── auth.py          # validación de X-API-Key
│   ├── ratelimit.py     # límite de requests por IP
│   ├── crud.py          # consultas y escrituras en la base
│   ├── models.py        # tablas (SQLAlchemy)
│   ├── schemas.py       # entrada y salida (Pydantic)
│   ├── database.py      # conexión y sesiones
│   └── config.py        # variables de entorno
├── tests/
├── railway.json         # despliegue en Railway
├── railpack.json
├── requirements.txt
└── .env                 # lo creas tú, no está en git
```

## Modelos

### Movie

| Campo | Tipo | Descripción |
|-------|------|-------------|
| `id` | Integer | Clave primaria |
| `title` | String | Título (no único; la clave natural es `imdb_id`) |
| `year` | Integer | Año de estreno (no negativo) |
| `directors` | list[Director] | Directores (relación muchos-a-muchos) |
| `genres` | list[Genre] | Géneros (relación muchos-a-muchos) |
| `imdb_id` | String | ID de IMDb (único, opcional) |
| `created_at` | DateTime | Fecha de creación |

En `POST`/`PUT` se envían como listas de nombres (`directors: ["Christopher Nolan"]`,
`genres: ["Drama", "Sci-Fi"]`); la API resuelve o crea los registros de `Director`/`Genre`
correspondientes (get-or-create por nombre único).

### Director / Genre

| Campo | Tipo | Descripción |
|-------|------|-------------|
| `id` | Integer | Clave primaria |
| `name` | String | Nombre único |

### Location

| Campo | Tipo | Descripción |
|-------|------|-------------|
| `id` | Integer | Clave primaria |
| `name` | String | Nombre de la locación |
| `location_type` | String | `exterior` / `interior` / `mixto` (opcional; la API no valida el valor) |
| `city` | String | Ciudad (opcional) |
| `country` | String | País |
| `latitude` | Float | Latitud, de -90 a 90 (opcional) |
| `longitude` | Float | Longitud, de -180 a 180 (opcional) |
| `description` | String | Descripción (opcional) |
| `created_at` | DateTime | Fecha de creación |

> La combinación `(latitude, longitude)` es única; las locaciones sin coordenadas no tienen esa restricción.

> `source_text` (interno, no expuesto en la API) guarda el string crudo de `filming_locations`
> del CSV de origen cuando la locación viene del pipeline de `movie_location_data_cl`; es la
> clave natural que usa el loader para hacer upsert sin duplicar ni re-geocodificar. Se escribe
> solo desde `POST /import/movies` y solo al insertar.

### MovieLocation

Tabla de asociación entre películas y locaciones.

| Campo | Tipo | Descripción |
|-------|------|-------------|
| `id` | Integer | Clave primaria |
| `movie_id` | Integer | FK a movies |
| `location_id` | Integer | FK a locations |
| `scene_description` | String | Descripción de la escena (opcional) |
| `notes` | Text | Notas adicionales (opcional) |
| `created_at` | DateTime | Fecha de creación |

> La combinación `(movie_id, location_id)` es única.

## Autenticación

Las lecturas (`GET`) son públicas. `POST`, `PUT` y `DELETE` requieren el header `X-API-Key`:

```bash
curl -X POST http://localhost:8000/movies/ \
  -H "X-API-Key: <tu-key>" -H "Content-Type: application/json" \
  -d '{"title": "Inception", "year": 2010}'
```

Sin key o con una inválida responde `401`. En Swagger UI (`/docs`) usa el botón **Authorize**.
La key es un secreto de servidor: úsala desde scripts, el pipeline de datos o un backend, nunca
la incluyas en un frontend público. Sirve la API solo por HTTPS en producción.

## Endpoints

> Los métodos `POST`, `PUT` y `DELETE` de todas las secciones requieren `X-API-Key`.
>
> En los listados, `limit` va de 1 a 500 (default 100); fuera de ese rango responde `400`.
> En `PUT`, los campos obligatorios (y `directors`/`genres`) se pueden omitir, pero no enviar como `null`.
>
> Los filtros de texto buscan coincidencias parciales, sin distinguir mayúsculas.

### Películas — `/movies`

| Método | Ruta | Descripción |
|--------|------|-------------|
| `GET` | `/movies/` | Listar películas (filtros: `title`, `genre`, `skip`, `limit`) |
| `POST` | `/movies/` | Crear película |
| `GET` | `/movies/{movie_id}` | Obtener película por ID |
| `GET` | `/movies/{movie_id}/locations` | Locaciones de una película (máximo 100, sin paginación) |
| `PUT` | `/movies/{movie_id}` | Actualizar película (solo los campos enviados) |
| `DELETE` | `/movies/{movie_id}` | Eliminar película y sus asociaciones (no las locaciones) |

### Locaciones — `/locations`

| Método | Ruta | Descripción |
|--------|------|-------------|
| `GET` | `/locations/` | Listar locaciones (filtros: `city`, `country`, `type`, `skip`, `limit`) |
| `POST` | `/locations/` | Crear locación |
| `GET` | `/locations/{location_id}` | Obtener locación por ID |
| `PUT` | `/locations/{location_id}` | Actualizar locación (solo los campos enviados) |
| `DELETE` | `/locations/{location_id}` | Eliminar locación |

### Asociaciones — `/movie-locations`

| Método | Ruta | Descripción |
|--------|------|-------------|
| `GET` | `/movie-locations/` | Listar asociaciones (`skip`, `limit`) |
| `POST` | `/movie-locations/` | Crear asociación |
| `DELETE` | `/movie-locations/{movie_location_id}` | Eliminar asociación |

### Carga masiva — `/import`

| Método | Ruta | Descripción |
|--------|------|-------------|
| `POST` | `/import/movies` | Upsert idempotente de películas con sus locaciones (requiere `X-API-Key`) |

Pensado para el pipeline de datos: un request procesa hasta 200 películas (más de eso responde `400`)
y cuenta como un solo request para el límite de requests.

```json
{"movies": [{
  "imdb_id": "tt0111161", "title": "The Shawshank Redemption", "year": 1994,
  "directors": ["Frank Darabont"], "genres": ["Drama"],
  "locations": [{"name": "Ohio State Reformatory", "city": "Mansfield", "country": "United States",
                 "latitude": 40.7719, "longitude": -82.5115, "source_text": "Mansfield, Ohio, USA"}]
}]}
```

- **Película**: se busca por `imdb_id` (requerido). Si existe, actualiza `title` y `year`; `directors` y
  `genres` **reemplazan** el conjunto (igual que `PUT /movies/{id}`).
- **Locación**: se busca por `latitude`/`longitude` (requeridos, comparación exacta de float, sin redondeo).
  Si existe, actualiza `name`, `city` y `country`; `source_text` solo se escribe al insertar y nunca se pisa.
  Si dos entradas comparten coordenadas gana la última del payload.
- **Asociación**: se crea si no existe y **nunca borra** las que no vengan en el payload ni toca
  `scene_description` / `notes`.
- **Todo o nada**: un request es una transacción. Es idempotente: reenviar el mismo payload no crea filas,
  así que se puede reintentar ante `429`, `503` o timeout. Una carrera concurrente puede dar `409` (reintentable).
- **Errores de validación**: `400` con la ruta del dato inválido, por ejemplo `movies.3.locations.0.latitude`.
- Un `imdb_id` repetido dentro del mismo lote se procesa en orden (la primera crea, la segunda actualiza).

Responde `200` con los conteos del lote. "updated" y "existing" significan que ya existía, haya cambiado o no:

```json
{"movies_created": 1, "movies_updated": 0, "locations_created": 1, "locations_updated": 0,
 "associations_created": 1, "associations_existing": 0}
```

### Códigos de error

Los errores devuelven JSON con un campo `detail`; los de validación agregan `errors` con el campo y el motivo.

| Código | Significado |
|--------|-------------|
| `400` | Datos o parámetros inválidos |
| `401` | API key ausente o inválida |
| `404` | El recurso no existe |
| `409` | Ya existe o viola una restricción de unicidad |
| `429` | Límite de requests superado; espera lo que indique `Retry-After` |
| `503` | Error en la base de datos |

## Licencia

MIT — ver [LICENSE](LICENSE).
