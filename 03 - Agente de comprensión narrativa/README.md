# Agente de comprensión narrativa

Ayuda a un lector a entender un libro que está leyendo: qué ocurre, dónde, quién participa y cómo
evoluciona cada personaje — sin revelarle nunca nada más allá del capítulo que indica haber leído.
Cuatro módulos: línea de tiempo global, cronología de personajes, fichas de personaje, y chat RAG
híbrido sobre el contenido del libro.

La documentación original está en [`documentación/`](documentación/) (`Concepto.txt`,
`Planeación.txt`, `Chat.txt`).

## Qué se practicó aquí

- El primer proyecto del curso con **base vectorial** (Qdrant Cloud) además de una base
  estructurada (Supabase/Postgres), y el primero que combina ambas en un **RAG híbrido**: las
  preguntas del chat se resuelven consultando primero datos estructurados (eventos, relaciones)
  y usando la búsqueda semántica para verificar y citar el texto original.
- Un **pipeline de ingesta de 17 pasos** (validación → extracción → normalización → detección de
  capítulos/escenas → chunking → embeddings → análisis narrativo secuencial con memoria
  jerárquica → síntesis por capítulo → línea de tiempo → grafo), cada paso registrado en
  `processing_steps` para poder ver el progreso en vivo desde el frontend.
- **Extracción narrativa con salida estructurada** (Pydantic + `response_schema`, sin function
  calling): el LLM analiza una escena a la vez, en orden estricto, con el estado global del libro
  como contexto — nunca en paralelo, porque cada llamada depende del resumen de la anterior.
- Separar extraer de explicar. La extracción por escena (pasos 13/14) produce metadatos para
  recuperación: títulos de evento, evidencia textual, importancia. Eso permite buscar, pero nadie
  entiende un libro leyendo una lista de títulos, así que el paso 14b añade una capa distinta: una
  llamada al LLM por capítulo que redacta prosa para alguien que no ha leído el libro —el recap del
  capítulo, el dossier de cada personaje (retrato, motivación, arco, rol) y la explicación de sus
  relaciones. Que la granularidad sea por capítulo no es casualidad: el modelo anti-spoiler ya
  filtra por capítulo, así que todo lo que se persiste con un `chapter_id` hereda ese filtrado sin
  escribir lógica nueva.
- Un **modelo dual de tiempo** por evento (`orden_narrativo`: orden de lectura, vs.
  `tiempo_historia_estimado`/relaciones `antes_de`/`después_de`/`simultáneo`: momento real dentro
  de la historia), para poder narrar flashbacks correctamente.
- **El control de spoilers como restricción de diseño transversal**, no como un filtro añadido al
  final: toda consulta (chat, ficha, cronología, línea de tiempo, grafo, búsqueda vectorial) pasa
  por `services/progreso_service.py`, la única función autorizada a leer el progreso del lector.
- Frontend con **React + Vite + TypeScript**, con un componente de línea de tiempo hecho a medida (carriles por lugar) y un grafo de relaciones con `@xyflow/react`.

## Arquitectura por capas

```
domain/         Enums cerrados y nombres de tablas (sin dependencias)
storage/        RepositorioBase (Supabase/fake) + VectorRepositorioBase (Qdrant/fake) — interfaces
                distintas a propósito: Qdrant no tiene "tablas" ni actualización parcial por campo
integrations/   gemini_client.py — salida estructurada + embeddings, rotación de keys, reintentos
pipeline/       Los 17 pasos de ingesta + runner.py (orquesta pasos 2-16, incremental por capítulo)
llm/            Schemas Pydantic (response_schema): extracción, síntesis por capítulo y chat
services/       progreso (spoilers), timeline, capítulos, personajes, grafo, chat — reglas de negocio
api/            FastAPI: subir libro, progreso, línea de tiempo (+ recaps), personajes, grafo, chat
frontend/       React + Vite + TS: biblioteca, procesamiento, línea de tiempo, personajes, grafo, chat
scripts/        aplicar_schema.py (psycopg2, DDL), crear_coleccion_qdrant.py, resintetizar_libro.py
```

### Reprocesar un libro cuando cambian los prompts

- `scripts/reingerir_libro.py <book_id>` — descarta los datos derivados del libro y vuelve a correr
  el pipeline entero con los prompts actuales, conservando el `book_id`, el archivo y el progreso
  de lectura. Es la única forma de que un libro ya ingerido gane los campos que produce el paso 13
  leyendo el texto (el relato de cada evento). A propósito rompe el invariante de "ningún DELETE"
  del esquema, pero de forma controlada: el borrado va en una sola transacción de psycopg2,
  respetando el orden de las claves foráneas.
- `scripts/resintetizar_libro.py <book_id>` — la variante barata: no toca los eventos, solo corre
  el paso 14b (≈1 llamada al LLM por capítulo) para generar recaps y dossiers. Útil cuando solo
  cambió el prompt de síntesis.

El pipeline es **incremental**: `agregar_capitulo` no reprocesa capítulos ya persistidos (el
`canonical.txt` se extiende por concatenación, el análisis narrativo retoma desde
`narrative_state.last_processed_scene_id`) — solo `timeline_generation` recalcula sobre todos los
eventos del libro, y es barato.

## Cómo correrlo

### Backend

1. `pip install -r requirements.txt`
2. `cp .env.example .env` — con `REPO_BACKEND=fake` y `VECTOR_BACKEND=fake` (valores por defecto)
   el proyecto corre sin ninguna credencial real.
3. `pytest` — 148 tests, ninguno requiere credenciales reales (corren contra `FakeRepositorio`,
   `FakeVectorRepositorio` y un cliente Gemini falso). Cubre: contrato de ambos repos, heurísticas
   deterministas de normalización/detección de capítulos/chunking, el pipeline completo de 16
   pasos de punta a punta, el filtro de spoilers (incluida la regresión de la fuga descrita
   arriba), el enrutamiento de intención del chat, y la rotación/reintentos de Gemini.
4. Para correr contra servicios reales: llena `SUPABASE_*`, `QDRANT_*`, `GOOGLE_API_KEY(_1..N)`,
   pon `REPO_BACKEND=supabase` y `VECTOR_BACKEND=qdrant`, corre
   `python -m scripts.aplicar_schema` y `python -m scripts.crear_coleccion_qdrant`, y levanta
   `uvicorn api.main:app --reload --port 8000`.

### Frontend

1. `cd frontend && npm install`
2. `cp .env.example .env` (por defecto apunta a `http://localhost:8000`)
3. `npm run dev` (puerto 5173) — necesita el backend corriendo.

### Variables de entorno clave (`.env`)

| Variable | Uso |
|---|---|
| `REPO_BACKEND`, `VECTOR_BACKEND` | `fake` (memoria, por defecto) o `supabase`/`qdrant` (reales) |
| `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `SUPABASE_DB_URL` | Postgres real (`SUPABASE_DB_URL` solo para `scripts/aplicar_schema.py`, DDL vía psycopg2 — PostgREST no permite crear tablas) |
| `QDRANT_CLUSTER_ENDPOINT`, `QDRANT_APY_KEY` | Qdrant Cloud real |
| `GOOGLE_API_KEY` o `GOOGLE_API_KEY_1..N` | Una o varias cuentas de Gemini, con rotación automática |
| `MODEL_ID`, `EMBEDDING_MODEL`, `EMBEDDING_DIMENSIONS` | Modelo de generación y de embeddings |
| `ESPERA_CUOTA_AGOTADA_SEGUNDOS` | Espera entre ciclos cuando TODAS las keys están sin cuota |