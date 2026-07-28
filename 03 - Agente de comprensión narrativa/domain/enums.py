"""Vocabulario cerrado del dominio. Todos los valores en minúsculas/snake_case porque se
persisten tal cual en columnas TEXT + CHECK (sin tipos ENUM nativos de Postgres, ver
storage/schema.sql)."""
from enum import Enum


class ProcessingStatus(str, Enum):
    UPLOAD = "upload"
    EXTRACTING = "extracting"
    PROCESSING = "processing"
    READY = "ready"
    ERROR = "error"


class StepStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class StepName(str, Enum):
    FILE_VALIDATION = "file_validation"
    TEXT_EXTRACTION = "text_extraction"
    TEXT_NORMALIZATION = "text_normalization"
    CHAPTER_DETECTION = "chapter_detection"
    CHAPTER_PERSISTENCE = "chapter_persistence"
    SCENE_DETECTION = "scene_detection"
    SCENE_PERSISTENCE = "scene_persistence"
    CHUNK_GENERATION = "chunk_generation"
    CHUNK_PERSISTENCE = "chunk_persistence"
    EMBEDDING_GENERATION = "embedding_generation"
    VECTOR_PERSISTENCE = "vector_persistence"
    NARRATIVE_CONTEXT_INITIALIZATION = "narrative_context_initialization"
    SEQUENTIAL_SCENE_ANALYSIS = "sequential_scene_analysis"
    NARRATIVE_STATE_UPDATE = "narrative_state_update"
    CHAPTER_SYNTHESIS = "chapter_synthesis"
    TIMELINE_GENERATION = "timeline_generation"
    GRAPH_GENERATION = "graph_generation"


class ChapterType(str, Enum):
    PROLOGUE = "prologue"
    CHAPTER = "chapter"
    INTERLUDE = "interlude"
    EPILOGUE = "epilogue"


class DetectionMethod(str, Enum):
    SEPARATOR = "separator"
    LLM = "llm"
    SINGLE_SCENE = "single_scene"


class EmbeddingStatus(str, Enum):
    PENDING = "pending"
    EMBEDDED = "embedded"
    FAILED = "failed"


class EntityType(str, Enum):
    CHARACTER = "character"
    LOCATION = "location"
    ORGANIZATION = "organization"
    OBJECT = "object"


class EventRole(str, Enum):
    PROTAGONISTA = "protagonista"
    PARTICIPANTE = "participante"
    TESTIGO = "testigo"
    MENCIONADO = "mencionado"
    AFECTADO_INDIRECTO = "afectado_indirecto"


class TimeRelationType(str, Enum):
    ANTES_DE = "antes_de"
    DESPUES_DE = "despues_de"
    SIMULTANEO = "simultaneo"
    DESCONOCIDO = "desconocido"
    APROXIMADO = "aproximado"


class TipoMencion(str, Enum):
    DIRECTA = "directa"
    ALIAS = "alias"
    IMPLICITA = "implicita"


class IntentConsulta(str, Enum):
    MOTIVACION_PERSONAJE = "character_motivation"
    RELACION = "relationship_query"
    CRONOLOGIA = "timeline_query"
    COMPARACION = "comparison"
    INTERPRETACION = "interpretation"
    ABIERTA = "open_question"
