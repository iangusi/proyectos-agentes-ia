-- Esquema estructurado de "Agente de comprensión narrativa". Aplicado por scripts/aplicar_schema.py.
-- Todo CREATE ... IF NOT EXISTS: idempotente, reejecutable sin romper nada.
-- Sin ENUM nativos (TEXT + CHECK) para evitar ALTER TYPE sin CLI de Supabase disponible.
-- Ningún DELETE en el diseño: todo es append-only o transición de estado.

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- ============================== LIBRO Y PIPELINE ==============================

CREATE TABLE IF NOT EXISTS books (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title TEXT NOT NULL,
    author TEXT,
    description TEXT,
    language_code TEXT NOT NULL DEFAULT 'es',
    publication_year INTEGER,
    source_filename TEXT NOT NULL,
    source_mime_type TEXT NOT NULL,
    source_file_size INTEGER NOT NULL,
    source_hash TEXT NOT NULL UNIQUE,
    source_storage_path TEXT NOT NULL,
    raw_text_path TEXT,
    canonical_text_path TEXT,
    chapter_count INTEGER NOT NULL DEFAULT 0,
    processing_status TEXT NOT NULL DEFAULT 'upload'
        CHECK (processing_status IN ('upload','extracting','processing','ready','error')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    processed_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS processing_steps (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    book_id UUID NOT NULL REFERENCES books(id),
    step_name TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending','running','completed','failed','skipped')),
    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,
    metrics JSONB NOT NULL DEFAULT '{}'::jsonb,
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_processing_steps_book ON processing_steps(book_id, step_name);

-- ============================== ESTRUCTURA NARRATIVA ==============================
-- Offsets siempre relativos al contenedor padre: chapters -> canonical.txt, scenes -> capítulo,
-- chunks -> escena. start_offset inclusivo, end_offset exclusivo.

CREATE TABLE IF NOT EXISTS chapters (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    book_id UUID NOT NULL REFERENCES books(id),
    sequence_number INTEGER NOT NULL,
    display_title TEXT NOT NULL,
    chapter_type TEXT NOT NULL DEFAULT 'chapter'
        CHECK (chapter_type IN ('prologue','chapter','interlude','epilogue')),
    content_text TEXT NOT NULL,
    word_count INTEGER NOT NULL DEFAULT 0,
    start_offset INTEGER NOT NULL,
    end_offset INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (book_id, sequence_number)
);
CREATE INDEX IF NOT EXISTS ix_chapters_book ON chapters(book_id);

CREATE TABLE IF NOT EXISTS scenes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    chapter_id UUID NOT NULL REFERENCES chapters(id),
    sequence_number INTEGER NOT NULL,
    title TEXT,
    content_text TEXT NOT NULL,
    start_offset INTEGER NOT NULL,
    end_offset INTEGER NOT NULL,
    word_count INTEGER NOT NULL DEFAULT 0,
    token_count INTEGER NOT NULL DEFAULT 0,
    detection_method TEXT NOT NULL
        CHECK (detection_method IN ('separator','llm','single_scene')),
    boundary_confidence REAL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (chapter_id, sequence_number)
);
CREATE INDEX IF NOT EXISTS ix_scenes_chapter ON scenes(chapter_id);

CREATE TABLE IF NOT EXISTS chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    scene_id UUID NOT NULL REFERENCES scenes(id),
    sequence_number INTEGER NOT NULL,
    content_text TEXT NOT NULL,
    start_offset INTEGER NOT NULL,
    end_offset INTEGER NOT NULL,
    token_count INTEGER NOT NULL DEFAULT 0,
    word_count INTEGER NOT NULL DEFAULT 0,
    overlap_before INTEGER NOT NULL DEFAULT 0,
    content_hash TEXT NOT NULL,
    embedding_status TEXT NOT NULL DEFAULT 'pending'
        CHECK (embedding_status IN ('pending','embedded','failed')),
    qdrant_point_id TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (scene_id, sequence_number)
);
CREATE INDEX IF NOT EXISTS ix_chunks_scene ON chunks(scene_id);

-- ============================== ENTIDADES ==============================

CREATE TABLE IF NOT EXISTS characters (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    book_id UUID NOT NULL REFERENCES books(id),
    canonical_name TEXT NOT NULL,
    description TEXT,
    status_text TEXT,
    first_appearance_chapter_id UUID REFERENCES chapters(id),
    last_seen_chapter_number INTEGER,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (book_id, canonical_name)
);
CREATE INDEX IF NOT EXISTS ix_characters_book ON characters(book_id);

CREATE TABLE IF NOT EXISTS locations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    book_id UUID NOT NULL REFERENCES books(id),
    canonical_name TEXT NOT NULL,
    region TEXT,
    location_type TEXT,
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (book_id, canonical_name)
);
CREATE INDEX IF NOT EXISTS ix_locations_book ON locations(book_id);

CREATE TABLE IF NOT EXISTS organizations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    book_id UUID NOT NULL REFERENCES books(id),
    canonical_name TEXT NOT NULL,
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (book_id, canonical_name)
);
CREATE INDEX IF NOT EXISTS ix_organizations_book ON organizations(book_id);

CREATE TABLE IF NOT EXISTS objects (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    book_id UUID NOT NULL REFERENCES books(id),
    canonical_name TEXT NOT NULL,
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (book_id, canonical_name)
);
CREATE INDEX IF NOT EXISTS ix_objects_book ON objects(book_id);

CREATE TABLE IF NOT EXISTS entity_aliases (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    book_id UUID NOT NULL REFERENCES books(id),
    entity_type TEXT NOT NULL CHECK (entity_type IN ('character','location','organization','object')),
    entity_id UUID NOT NULL,
    alias TEXT NOT NULL,
    is_canonical BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (book_id, entity_type, alias)
);
CREATE INDEX IF NOT EXISTS ix_entity_aliases_entity ON entity_aliases(entity_type, entity_id);

CREATE TABLE IF NOT EXISTS character_personality_snapshots (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    character_id UUID NOT NULL REFERENCES characters(id),
    chapter_id UUID NOT NULL REFERENCES chapters(id),
    summary TEXT NOT NULL,
    traits JSONB NOT NULL DEFAULT '[]'::jsonb,
    description TEXT,     -- descripción del personaje TAL COMO SE CONOCÍA hasta este capítulo
    status_text TEXT,     -- estado conocido TAL COMO SE CONOCÍA hasta este capítulo
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (character_id, chapter_id)
);
CREATE INDEX IF NOT EXISTS ix_personality_snapshots_character ON character_personality_snapshots(character_id);

-- ============================== EVENTOS Y RELACIONES ==============================
-- Modelo dual de tiempo: orden_narrativo (orden de lectura) vs tiempo_historia_estimado
-- (momento real dentro de la historia), con relaciones antes_de/despues_de/simultaneo cuando
-- no hay fecha exacta.

CREATE TABLE IF NOT EXISTS events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    book_id UUID NOT NULL REFERENCES books(id),
    chapter_id UUID NOT NULL REFERENCES chapters(id),
    scene_id UUID REFERENCES scenes(id),
    location_id UUID REFERENCES locations(id),
    title TEXT NOT NULL,
    description TEXT,       -- el RELATO del evento en prosa continua (lo escribe el paso 13/14)
    immediate_cause TEXT,   -- heredadas del diseño inicial; ya no se pueblan: la causa y la
    consequence TEXT,       -- consecuencia van hiladas dentro del propio relato, no aparte
    importance INTEGER NOT NULL DEFAULT 1 CHECK (importance BETWEEN 1 AND 5),
    evidence_text TEXT NOT NULL,
    orden_narrativo INTEGER,
    tiempo_historia_estimado TIMESTAMPTZ,
    time_relation_type TEXT NOT NULL DEFAULT 'desconocido'
        CHECK (time_relation_type IN ('antes_de','despues_de','simultaneo','desconocido','aproximado')),
    related_event_id UUID REFERENCES events(id),
    parallel_group_id UUID,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_events_book ON events(book_id);
CREATE INDEX IF NOT EXISTS ix_events_chapter ON events(chapter_id);
CREATE INDEX IF NOT EXISTS ix_events_orden_narrativo ON events(book_id, orden_narrativo);

CREATE TABLE IF NOT EXISTS event_participants (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_id UUID NOT NULL REFERENCES events(id),
    character_id UUID NOT NULL REFERENCES characters(id),
    role TEXT NOT NULL CHECK (role IN ('protagonista','participante','testigo','mencionado','afectado_indirecto')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (event_id, character_id)
);
CREATE INDEX IF NOT EXISTS ix_event_participants_character ON event_participants(character_id);

CREATE TABLE IF NOT EXISTS relationships (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    book_id UUID NOT NULL REFERENCES books(id),
    source_character_id UUID NOT NULL REFERENCES characters(id),
    target_character_id UUID NOT NULL REFERENCES characters(id),
    relationship_type TEXT NOT NULL,
    weight REAL NOT NULL DEFAULT 1.0,
    valid_from_chapter INTEGER,
    valid_to_chapter INTEGER,
    origin_event_id UUID REFERENCES events(id),
    description TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_relationships_book ON relationships(book_id);
CREATE INDEX IF NOT EXISTS ix_relationships_source ON relationships(source_character_id);
CREATE INDEX IF NOT EXISTS ix_relationships_target ON relationships(target_character_id);

-- ============================== SÍNTESIS PARA EL LECTOR ==============================
-- Capa distinta de las anteriores: aquí no hay metadatos de recuperación sino PROSA escrita para
-- alguien que no ha leído el libro (paso 14b). Todo cuelga de un chapter_id, así que el filtrado
-- por progreso del lector que ya existe (services/progreso_service) las protege sin código nuevo.

-- Dos longitudes del mismo relato, no dos tipos de contenido: `resumen_breve` es lo que se lee de
-- un vistazo en la línea de tiempo para seguir el hilo, `resumen_extenso` el capítulo contado
-- entero al desplegarlo.
CREATE TABLE IF NOT EXISTS chapter_summaries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    book_id UUID NOT NULL REFERENCES books(id),
    chapter_id UUID NOT NULL REFERENCES chapters(id),
    resumen_breve TEXT,
    resumen_extenso TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (chapter_id)
);
CREATE INDEX IF NOT EXISTS ix_chapter_summaries_book ON chapter_summaries(book_id);

-- Explicación de una relación TAL COMO SE CONOCÍA hasta este capítulo. Existe por la misma razón
-- que character_personality_snapshots: relationships.description es una caché mutable que refleja
-- siempre el último capítulo procesado, así que leerla directo desde un endpoint filtrado por
-- progreso filtra revelaciones futuras.
CREATE TABLE IF NOT EXISTS relationship_snapshots (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    relationship_id UUID NOT NULL REFERENCES relationships(id),
    chapter_id UUID NOT NULL REFERENCES chapters(id),
    explicacion TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (relationship_id, chapter_id)
);
CREATE INDEX IF NOT EXISTS ix_relationship_snapshots_relationship ON relationship_snapshots(relationship_id);

-- ============================== PROGRESO Y MEMORIA JERÁRQUICA ==============================

CREATE TABLE IF NOT EXISTS reader_progress (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    book_id UUID NOT NULL REFERENCES books(id),
    user_id UUID,
    last_read_chapter INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_reader_progress_book_sin_usuario
    ON reader_progress(book_id) WHERE user_id IS NULL;

CREATE TABLE IF NOT EXISTS narrative_state (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    book_id UUID NOT NULL UNIQUE REFERENCES books(id),
    global_state JSONB NOT NULL DEFAULT '{}'::jsonb,
    chapter_state JSONB NOT NULL DEFAULT '{}'::jsonb,
    scene_memory JSONB NOT NULL DEFAULT '{}'::jsonb,
    last_processed_chapter_id UUID REFERENCES chapters(id),
    last_processed_scene_id UUID REFERENCES scenes(id),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS narrative_state_checkpoints (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    book_id UUID NOT NULL REFERENCES books(id),
    scene_id UUID NOT NULL REFERENCES scenes(id),
    global_state JSONB NOT NULL,
    chapter_state JSONB NOT NULL,
    scene_memory JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (book_id, scene_id)
);

-- ============================== MIGRACIONES IDEMPOTENTES ==============================
-- CREATE TABLE IF NOT EXISTS no agrega columnas a una tabla ya existente; estas sí, así que
-- este archivo se puede re-ejecutar tanto en una base nueva como en una ya inicializada.

ALTER TABLE character_personality_snapshots ADD COLUMN IF NOT EXISTS description TEXT;
ALTER TABLE character_personality_snapshots ADD COLUMN IF NOT EXISTS status_text TEXT;

-- Dossier del personaje por capítulo (paso 14b). Se leen con el mismo forward-scan que
-- description/status_text, así que también están a salvo de spoilers.
ALTER TABLE character_personality_snapshots ADD COLUMN IF NOT EXISTS retrato TEXT;
ALTER TABLE character_personality_snapshots ADD COLUMN IF NOT EXISTS motivacion TEXT;
ALTER TABLE character_personality_snapshots ADD COLUMN IF NOT EXISTS arco TEXT;
ALTER TABLE character_personality_snapshots ADD COLUMN IF NOT EXISTS rol TEXT;

-- Resumen narrado de la escena y qué hace cada personaje en ella: los persiste el paso 14 para
-- que el paso 14b (y scripts/resintetizar_libro.py) puedan redactar el recap del capítulo sin
-- volver a analizar escena por escena.
ALTER TABLE scenes ADD COLUMN IF NOT EXISTS resumen TEXT;
ALTER TABLE scenes ADD COLUMN IF NOT EXISTS notas_personajes JSONB NOT NULL DEFAULT '[]'::jsonb;

-- Reanudación de procesamiento (botón "Reintentar"): qué operación y archivo estaban en curso la
-- última vez que se llamó a procesar_libro_nuevo/agregar_capitulo, hasta que SU paso de
-- persistencia de capítulos completa con éxito (momento en que se limpian a "") — a partir de ahí
-- reanudar es siempre el mismo bucle de escenas, sin importar el origen de la operación.
ALTER TABLE books ADD COLUMN IF NOT EXISTS pending_operation TEXT
    CHECK (pending_operation IS NULL OR pending_operation IN ('', 'initial', 'add_chapter'));
ALTER TABLE books ADD COLUMN IF NOT EXISTS pending_source_path TEXT;

-- Digest acumulado de la historia hasta este capítulo (tamaño acotado, ver
-- llm/schemas_sintesis.py::SintesisCapitulo.resumen_acumulado_historia): evita que el contexto de
-- la síntesis del siguiente capítulo tenga que concatenar el resumen_breve de TODOS los capítulos
-- anteriores sin límite en libros largos.
ALTER TABLE chapter_summaries ADD COLUMN IF NOT EXISTS resumen_acumulado TEXT;
