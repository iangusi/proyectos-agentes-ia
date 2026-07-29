import type {
  Cronologia,
  FichaPersonaje,
  Grafo,
  Libro,
  LineaTiempo,
  MensajeChat,
  PasoProcesamiento,
  PersonajeResumen,
  Progreso,
  RespuestaChat,
  ResumenesCapitulo,
} from "../types/modelos";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

/** Error de API que conserva el status HTTP.
 *
 * Existe porque no distinguirlo salió caro: la ficha de personaje trataba cualquier fallo como
 * "este personaje aún no ha aparecido con tu progreso", así que un 500 del backend (una tabla que
 * faltaba en Supabase) se mostró durante toda una ronda como si fuera el filtro de spoilers
 * funcionando bien. Un 404 significa "no visible todavía"; cualquier otro código es una avería y
 * hay que decirlo.
 */
export class ErrorApi extends Error {
  // Campo declarado y asignado aparte, no como parámetro-propiedad del constructor: el tsconfig
  // usa `erasableSyntaxOnly`, que prohíbe la sintaxis de TS sin equivalente en JS plano.
  status: number;

  constructor(mensaje: string, status: number) {
    super(mensaje);
    this.name = "ErrorApi";
    this.status = status;
  }
}

async function solicitar<T>(ruta: string, opciones: RequestInit = {}): Promise<T> {
  const esFormData = opciones.body instanceof FormData;
  const respuesta = await fetch(`${API_BASE_URL}${ruta}`, {
    ...opciones,
    headers: esFormData ? opciones.headers : { "Content-Type": "application/json", ...opciones.headers },
  });

  if (!respuesta.ok) {
    let detalle: unknown;
    try {
      detalle = await respuesta.json();
    } catch {
      detalle = await respuesta.text();
    }
    const mensaje = typeof detalle === "string" ? detalle : JSON.stringify(detalle);
    throw new ErrorApi(mensaje || `Error ${respuesta.status}`, respuesta.status);
  }
  if (respuesta.status === 204) return undefined as T;
  return (await respuesta.json()) as T;
}

export const api = {
  listarLibros: () => solicitar<Libro[]>("/libros"),
  obtenerLibro: (bookId: string) => solicitar<Libro>(`/libros/${bookId}`),
  obtenerProcesamiento: (bookId: string) => solicitar<PasoProcesamiento[]>(`/libros/${bookId}/procesamiento`),
  subirLibro: (formData: FormData) =>
    solicitar<{ book_id: string; processing_status: string }>("/libros", { method: "POST", body: formData }),
  agregarCapitulo: (bookId: string, formData: FormData) =>
    solicitar<{ book_id: string; processing_status: string }>(`/libros/${bookId}/capitulos`, { method: "POST", body: formData }),
  reintentarProcesamiento: (bookId: string) =>
    solicitar<{ book_id: string; processing_status: string }>(`/libros/${bookId}/reintentar`, { method: "POST" }),
  eliminarLibro: (bookId: string) => solicitar<void>(`/libros/${bookId}`, { method: "DELETE" }),

  obtenerProgreso: (bookId: string) => solicitar<Progreso>(`/libros/${bookId}/progreso`),
  fijarProgreso: (bookId: string, lastReadChapter: number) =>
    solicitar<Progreso>(`/libros/${bookId}/progreso`, {
      method: "PUT",
      body: JSON.stringify({ last_read_chapter: lastReadChapter }),
    }),

  obtenerLineaTiempo: (bookId: string, orden: "narrativo" | "historia") =>
    solicitar<LineaTiempo>(`/libros/${bookId}/linea-tiempo?orden=${orden}`),
  obtenerResumenesCapitulo: (bookId: string) =>
    solicitar<ResumenesCapitulo>(`/libros/${bookId}/linea-tiempo/capitulos`),

  listarPersonajes: (bookId: string) => solicitar<PersonajeResumen[]>(`/libros/${bookId}/personajes`),
  obtenerFicha: (bookId: string, characterId: string) => solicitar<FichaPersonaje>(`/libros/${bookId}/personajes/${characterId}`),
  obtenerCronologia: (bookId: string, characterId: string) =>
    solicitar<Cronologia>(`/libros/${bookId}/personajes/${characterId}/cronologia`),

  obtenerGrafo: (bookId: string) => solicitar<Grafo>(`/libros/${bookId}/grafo`),

  enviarPregunta: (bookId: string, pregunta: string, historial: MensajeChat[] = []) =>
    solicitar<RespuestaChat>(`/libros/${bookId}/chat`, {
      method: "POST",
      body: JSON.stringify({ pregunta, historial }),
    }),
};
