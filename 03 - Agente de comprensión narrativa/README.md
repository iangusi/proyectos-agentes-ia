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
  y usando la búsqueda semántica para verificar y citar el texto original, no al revés.
- Un **pipeline de ingesta de 17 pasos** (validación → extracción → normalización → detección de
  capítulos/escenas → chunking → embeddings → análisis narrativo secuencial con memoria
  jerárquica → síntesis por capítulo → línea de tiempo → grafo), cada paso registrado en
  `processing_steps` para poder ver el progreso en vivo desde el frontend.
- **Extracción narrativa con salida estructurada** (Pydantic + `response_schema`, sin function
  calling): el LLM analiza una escena a la vez, en orden estricto, con el estado global del libro
  como contexto — nunca en paralelo, porque cada llamada depende del resumen de la anterior.
- **Separar extraer de explicar.** La extracción por escena (pasos 13/14) produce metadatos para
  recuperación: títulos de evento, evidencia textual, importancia. Eso permite buscar, pero nadie
  entiende un libro leyendo una lista de títulos. El paso 14b añade una capa distinta —una llamada
  al LLM por capítulo que redacta **prosa para alguien que no ha leído el libro**: el recap del
  capítulo, el dossier de cada personaje (retrato, motivación, arco, rol) y la explicación de sus
  relaciones. La granularidad es el capítulo a propósito: el modelo anti-spoiler ya es por
  capítulo, así que todo lo que se persiste con un `chapter_id` hereda el filtrado por progreso
  sin lógica nueva.
- **Un solo campo de prosa gana a cuatro campos etiquetados.** La primera versión pedía al modelo
  `descripcion` + `causa_inmediata` + `consecuencia` + `por_que_importa` por evento, y el resultado
  era una ficha técnica que el lector tenía que recomponer mentalmente. Sustituirlos por un único
  `relato` —con la instrucción explícita de hilar causa y consecuencia dentro del texto— produjo
  algo que se lee de corrido, gastando menos tokens. Lección aplicable a cualquier salida
  estructurada: **el schema decide la forma del resultado**, así que si quieres un relato, pide un
  campo, no un formulario.
- Un **modelo dual de tiempo** por evento (`orden_narrativo`: orden de lectura, vs.
  `tiempo_historia_estimado`/relaciones `antes_de`/`después_de`/`simultáneo`: momento real dentro
  de la historia), para poder narrar flashbacks correctamente.
- **El control de spoilers como restricción de diseño transversal**, no como un filtro añadido al
  final: toda consulta (chat, ficha, cronología, línea de tiempo, grafo, búsqueda vectorial) pasa
  por `services/progreso_service.py`, la única función autorizada a leer el progreso del lector.
- El primer frontend del curso fuera de Streamlit: **React + Vite + TypeScript**, con un
  componente de línea de tiempo hecho a medida (carriles por lugar) y un grafo de relaciones con
  `@xyflow/react`.
- Diagnosticar y corregir **bugs reales que solo aparecieron contra servicios en la nube de
  verdad** (ver más abajo) — nada de esto era detectable contra fakes/mocks.

## Un bug de spoilers real, encontrado verificando en vivo

El hallazgo más importante de este proyecto: en la primera corrida completa contra datos reales,
el chat reveló una relación (personaje X es hijo de Y) que solo debía conocerse a partir de un
capítulo posterior al progreso de lectura configurado. La causa: `characters.description` es un
campo mutable que el pipeline actualiza cada vez que aprende algo nuevo sobre un personaje, así
que siempre refleja el **último capítulo procesado**, sin importar hasta dónde haya leído el
lector — y tanto la ficha de personaje como el chat lo leían directo.

La corrección fue tratar la descripción de un personaje igual que su evolución de personalidad:
`character_personality_snapshots` ahora guarda `description`/`status_text` **por capítulo**, y
`personajes_service.obtener_ficha` reconstruye "qué se sabía hasta el capítulo N" con un
forward-scan de esos snapshots ya filtrados por progreso — nunca leyendo el valor "actual". Ver
`pipeline/paso_14_narrative_state_update.py::_registrar_snapshot_personaje` y el test de
regresión `test_snapshot_de_capitulo_posterior_no_pisa_el_del_capitulo_anterior`.

Al enriquecer las descripciones apareció **la misma trampa una segunda vez**, en
`relationships.description`: otra caché mutable que `obtener_ficha` leía directo, filtrando solo
por `valid_from_chapter`. Una relación nacida en el capítulo 1 cuya descripción se reescribe en el
7 filtraba el 7 a quien iba por el 2. Se corrigió igual, con `relationship_snapshots` por capítulo
y forward-scan (`test_explicacion_de_relacion_no_filtra_una_revelacion_de_capitulo_futuro`). La
lección: **cualquier columna que el pipeline sobreescriba al aprender algo nuevo es una fuga de
spoilers en potencia**; si un endpoint filtrado por progreso necesita ese dato, tiene que existir
una versión por capítulo.

## Otros hallazgos de la verificación en vivo (Fase 9)

- **Qdrant Cloud exige un índice de payload explícito** para poder filtrar por un campo (`book_id`,
  `chapter_number`, `characters`) — sin esto, `buscar_similares` fallaba con 400 aunque el código
  fuera correcto contra el fake. Ver `scripts/crear_coleccion_qdrant.py`.
- **Sin reintentos, un solo 503/504 transitorio de Gemini abortaba todo el pipeline** a mitad de
  una ingesta de varios minutos. `integrations/gemini_client.py` ahora reintenta con backoff ante
  errores de servidor (5xx) y cuota (429).
- **La cuota gratuita de Gemini es de 20 solicitudes/día por modelo** — insuficiente para iterar.
  El cliente ahora **rota automáticamente entre varias API keys** (`GOOGLE_API_KEY_1..N`) cuando
  una se queda sin cuota, y si todas están agotadas, espera y reintenta el ciclo completo
  periódicamente en vez de fallar (útil porque el pipeline corre en un `BackgroundTask`, no
  bloquea ninguna respuesta HTTP).
- Gemini devuelve **ocasionalmente texto con acentos mal codificados** (mojibake tipo
  "Doña" → "DoÃ±a") en la salida estructurada — un defecto de generación del modelo, verificado
  aislando cada capa (SDK, Pydantic, round-trip a Supabase, todas correctas). Se repara con una
  heurística reversible (`_reparar_mojibake`) antes de parsear el JSON.
- **Un único cliente de Supabase compartido revienta bajo peticiones concurrentes.** FastAPI corre
  cada endpoint síncrono en un hilo del threadpool, así que dos peticiones a la vez (la página de
  personaje pide ficha y cronología en paralelo) usaban la misma conexión HTTP/2, cuya máquina de
  estados no es segura entre hilos: en Windows fallaba con `WinError 10035` y el manejador de
  errores lo convertía en un 503 aparentemente aleatorio. `storage/supabase_repo.py` usa ahora
  `threading.local()` — un cliente por hilo, sin serializar nada con locks.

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
  el pipeline entero con los prompts actuales, **conservando el `book_id`, el archivo y el progreso
  de lectura**. Es la única forma de que un libro ya ingerido gane los campos que produce el paso
  13 leyendo el texto (el relato de cada evento). Rompe a propósito el invariante "ningún DELETE"
  del esquema: el borrado va en una sola transacción de psycopg2, en orden de claves foráneas.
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

## Libro de prueba

[`data/libros_prueba/El Faro de Dos Mareas.txt`](data/libros_prueba/El%20Faro%20de%20Dos%20Mareas.txt)
es un relato corto original (sin derechos de autor), escrito específicamente para probar el
sistema: 4 capítulos, 4 personajes, 2 lugares, y un evento narrado como recuerdo (la tormenta de
"hace diez años") para validar el modelo dual de tiempo — y un giro final (capítulo IV) que sirve
para verificar en el navegador que el chat no lo revela antes de tiempo.
