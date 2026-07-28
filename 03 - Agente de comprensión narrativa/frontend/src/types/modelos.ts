export type ProcessingStatus = "upload" | "extracting" | "processing" | "ready" | "error";
export type StepStatus = "pending" | "running" | "completed" | "failed" | "skipped";

export interface Libro {
  id: string;
  title: string;
  author: string | null;
  description: string | null;
  language_code: string;
  publication_year: number | null;
  source_filename: string;
  chapter_count: number;
  processing_status: ProcessingStatus;
  created_at: string;
  processed_at: string | null;
}

export interface PasoProcesamiento {
  id: string;
  book_id: string;
  step_name: string;
  status: StepStatus;
  started_at: string | null;
  finished_at: string | null;
  metrics: Record<string, unknown>;
  error_message: string | null;
}

export interface Progreso {
  book_id: string;
  last_read_chapter: number;
}

export interface PersonajeResumen {
  id: string;
  canonical_name: string;
  first_appearance_chapter_number: number | null;
  last_seen_chapter_number: number;
}

export interface Relacion {
  /** Id de la relación. Dos personajes pueden tener más de un vínculo, así que `personaje_id`
   * no sirve como clave de lista. */
  id: string;
  personaje_id: string;
  personaje_nombre: string;
  tipo_relacion: string;
  descripcion: string | null;
  peso: number;
}

export interface EventoPrincipal {
  event_id: string;
  title: string;
  chapter_number: number;
  importance: number;
  role: string;
  relato: string | null;
  location: string | null;
}

export interface RasgoPersonalidad {
  trait: string;
  evidence_text: string;
}

export interface EvolucionPersonalidad {
  chapter_number: number;
  summary: string;
  traits: RasgoPersonalidad[];
}

export interface FichaPersonaje {
  id: string;
  canonical_name: string;
  aliases: string[];
  description: string | null;
  status_text: string | null;
  /** Dossier redactado por el paso 14b, reconstruido hasta el capítulo leído. */
  retrato: string | null;
  motivacion: string | null;
  arco: string | null;
  rol: string | null;
  first_appearance_chapter_number: number | null;
  relaciones: Relacion[];
  eventos_principales: EventoPrincipal[];
  evolucion_personalidad: EvolucionPersonalidad[];
}

export interface EventoCronologia {
  event_id: string;
  event: string;
  chapter: number | null;
  location: string | null;
  role: string;
  relato: string | null;
  importance: number | null;
}

export interface Cronologia {
  character_id: string;
  timeline: EventoCronologia[];
}

export interface ParticipanteEvento {
  personaje_id: string;
  nombre: string;
  rol: string | null;
}

export interface EventoTimeline {
  event_id: string;
  orden_narrativo: number | null;
  chapter_number: number | null;
  chapter_title: string | null;
  scene_id: string | null;
  title: string;
  /** El relato del evento en prosa (paso 13): sin él el eje son solo títulos. */
  relato: string | null;
  location_name: string;
  characters: string[];
  participantes: ParticipanteEvento[];
  importance: number;
  time_relation_type: string;
  tiempo_historia_estimado: string | null;
  parallel_with: string[];
}

export interface LaneTimeline {
  location_id: string | null;
  location_name: string;
  events: EventoTimeline[];
}

export interface LineaTiempo {
  book_id: string;
  ultimo_capitulo_permitido: number;
  lanes: LaneTimeline[];
}

export interface NodoGrafo {
  id: string;
  type: "character" | "location" | "event";
  label: string;
}

export interface AristaGrafo {
  source: string;
  target: string;
  relation: string;
  weight: number;
}

export interface Grafo {
  book_id: string;
  nodes: NodoGrafo[];
  edges: AristaGrafo[];
}

export interface ResumenCapitulo {
  chapter_id: string;
  chapter_number: number;
  chapter_title: string | null;
  /** Dos longitudes del mismo relato: el breve se ve siempre, el extenso al desplegar. */
  resumen_breve: string | null;
  resumen_extenso: string | null;
}

export interface ResumenesCapitulo {
  book_id: string;
  ultimo_capitulo_permitido: number;
  capitulos: ResumenCapitulo[];
}

export interface Cita {
  chapter_number: number;
  scene_id: string;
  chunk_id: string | null;
}

export interface MensajeChat {
  autor: "usuario" | "agente";
  texto: string;
}

export interface RespuestaChat {
  respuesta: string;
  es_interpretacion: boolean;
  puntos_clave: string[];
  contexto_para_entender: string | null;
  citas: Cita[];
}
