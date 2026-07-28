import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ErrorApi } from "../api/client";
import { Acordeon } from "../components/Acordeon";
import { Prosa } from "../components/Prosa";
import { useCronologia, useFichaPersonaje } from "../hooks/usePersonajes";
import { useProgreso } from "../hooks/useProgreso";

function iniciales(nombre: string): string {
  return nombre
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((parte) => parte[0]?.toUpperCase())
    .join("");
}

export function PersonajeDetallePage() {
  const { bookId = "", characterId = "" } = useParams<{ bookId: string; characterId: string }>();
  const { data: progreso } = useProgreso(bookId);
  const { data: ficha, isLoading, isError, error } = useFichaPersonaje(bookId, characterId, progreso?.last_read_chapter);
  const { data: cronologia } = useCronologia(bookId, characterId, progreso?.last_read_chapter);
  const [snapshotAbierto, setSnapshotAbierto] = useState<number | null>(null);

  if (isLoading) return <p className="pagina">Cargando…</p>;
  if (isError || !ficha) {
    // Solo un 404 significa "aún no ha aparecido". Cualquier otro código es una avería y hay que
    // mostrarla: tratarlas todas igual escondió un 500 real detrás del mensaje de spoilers.
    const esOcultoPorProgreso = error instanceof ErrorApi && error.status === 404;
    return (
      <div className="pagina">
        {esOcultoPorProgreso ? (
          <p className="vacio">Este personaje no existe todavía con tu progreso de lectura actual.</p>
        ) : (
          <p className="error">No se pudo cargar la ficha: {(error as Error)?.message ?? "error desconocido"}</p>
        )}
        <Link to={`/libros/${bookId}/personajes`}>← Volver a personajes</Link>
      </div>
    );
  }

  // `retrato` lo escribe el paso 14b; `description` es el fragmento suelto que dejó una escena.
  // Se prefiere el primero y se cae al segundo para libros ingeridos antes de la síntesis.
  const presentacion = ficha.retrato ?? ficha.description;

  return (
    <div className="pagina ficha-personaje">
      <Link to={`/libros/${bookId}/personajes`}>← Volver a personajes</Link>

      <div className="ficha-cabecera">
        <span className="ficha-avatar" aria-hidden="true">
          {iniciales(ficha.canonical_name)}
        </span>
        <div>
          <h1>{ficha.canonical_name}</h1>
          {ficha.aliases.length > 0 && <p className="ficha-aliases">También conocido como: {ficha.aliases.join(", ")}</p>}
          {ficha.rol && <p className="ficha-rol">{ficha.rol}</p>}
        </div>
      </div>

      <Prosa texto={presentacion} className="prosa-retrato" />

      {ficha.motivacion && (
        <div className="bloque-destacado">
          <h4>Qué quiere</h4>
          <Prosa texto={ficha.motivacion} />
        </div>
      )}

      {ficha.arco && (
        <div className="bloque-destacado">
          <h4>Cómo ha cambiado hasta aquí</h4>
          <Prosa texto={ficha.arco} />
        </div>
      )}

      {ficha.status_text && (
        <div className="bloque-destacado">
          <h4>Dónde está ahora</h4>
          <Prosa texto={ficha.status_text} />
        </div>
      )}

      <div className="ficha-acciones">
        <Link to={`/libros/${bookId}/grafo?resaltar=${ficha.id}`} className="enlace-boton">
          Ver en el grafo
        </Link>
      </div>

      <Acordeon titulo="Relaciones" badge={ficha.relaciones.length} defaultOpen>
        <ul className="lista-detallada">
          {ficha.relaciones.map((relacion) => (
            <li key={relacion.id}>
              <div className="lista-detallada-titulo">
                <Link to={`/libros/${bookId}/personajes/${relacion.personaje_id}`}>{relacion.personaje_nombre}</Link>
                <span className="etiqueta-tenue">{relacion.tipo_relacion}</span>
              </div>
              {relacion.descripcion && <Prosa texto={relacion.descripcion} />}
            </li>
          ))}
        </ul>
        {ficha.relaciones.length === 0 && <p className="vacio">Sin relaciones conocidas todavía.</p>}
      </Acordeon>

      <Acordeon titulo="Eventos principales" badge={ficha.eventos_principales.length}>
        <ul className="lista-detallada">
          {ficha.eventos_principales.map((evento) => (
            <li key={evento.event_id}>
              <div className="lista-detallada-titulo">
                <strong>
                  Cap. {evento.chapter_number} — {evento.title}
                </strong>
                <span className="etiqueta-tenue">
                  {evento.role}
                  {evento.location ? ` · ${evento.location}` : ""}
                </span>
              </div>
              {evento.relato && <Prosa texto={evento.relato} />}
            </li>
          ))}
        </ul>
        {ficha.eventos_principales.length === 0 && <p className="vacio">Sin eventos principales todavía.</p>}
      </Acordeon>

      <Acordeon titulo="Evolución de personalidad" badge={ficha.evolucion_personalidad.length}>
        <ul className="mini-timeline-vertical">
          {ficha.evolucion_personalidad.map((snapshot, indice) => (
            <li key={indice} className="mini-timeline-item">
              <button
                type="button"
                className="mini-timeline-cabecera"
                onClick={() => setSnapshotAbierto((actual) => (actual === indice ? null : indice))}
              >
                <span>Cap. {snapshot.chapter_number}</span>
                <span>{snapshot.summary}</span>
              </button>
              {snapshotAbierto === indice && snapshot.traits.length > 0 && (
                <ul className="mini-timeline-rasgos">
                  {snapshot.traits.map((rasgo, j) => (
                    <li key={j}>
                      {rasgo.trait} — <em>{rasgo.evidence_text}</em>
                    </li>
                  ))}
                </ul>
              )}
            </li>
          ))}
        </ul>
        {ficha.evolucion_personalidad.length === 0 && <p className="vacio">Aún no hay rasgos observados.</p>}
      </Acordeon>

      <Acordeon titulo="Cronología" badge={cronologia?.timeline.length ?? 0}>
        <ul className="lista-detallada">
          {cronologia?.timeline.map((evento) => (
            <li key={evento.event_id}>
              <div className="lista-detallada-titulo">
                <strong>
                  Cap. {evento.chapter} — {evento.event}
                </strong>
                <span className="etiqueta-tenue">
                  {evento.role}
                  {evento.location ? ` · ${evento.location}` : ""}
                </span>
              </div>
              {evento.relato && <Prosa texto={evento.relato} />}
            </li>
          ))}
        </ul>
        {cronologia?.timeline.length === 0 && <p className="vacio">Sin eventos en su cronología todavía.</p>}
      </Acordeon>
    </div>
  );
}
