import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import { useFichaPersonaje } from "../hooks/usePersonajes";
import { Prosa } from "./Prosa";

interface Props {
  bookId: string;
  characterId: string;
  ultimoCapitulo: number | undefined;
  onClose: () => void;
}

function iniciales(nombre: string): string {
  return nombre
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((parte) => parte[0]?.toUpperCase())
    .join("");
}

export function PersonajePopover({ bookId, characterId, ultimoCapitulo, onClose }: Props) {
  const { data: ficha, isLoading, isError } = useFichaPersonaje(bookId, characterId, ultimoCapitulo);
  const [snapshotActivoIdx, setSnapshotActivoIdx] = useState<number | null>(null);
  
  // Custom states for collapsible sections in the popup
  const [relacionesAbiertas, setRelacionesAbiertas] = useState(false);
  const [eventosAbiertos, setEventosAbiertos] = useState(false);

  // Reset the active snapshot when a new character is loaded
  useEffect(() => {
    if (ficha && ficha.evolucion_personalidad.length > 0) {
      setSnapshotActivoIdx(ficha.evolucion_personalidad.length - 1);
    } else {
      setSnapshotActivoIdx(null);
    }
  }, [ficha]);

  // Handle Escape key to close popup
  useEffect(() => {
    function alPresionarTecla(e: globalThis.KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    window.addEventListener("keydown", alPresionarTecla);
    return () => window.removeEventListener("keydown", alPresionarTecla);
  }, [onClose]);

  const activeSnapshot = (ficha && snapshotActivoIdx !== null)
    ? ficha.evolucion_personalidad[snapshotActivoIdx]
    : null;

  return (
    <div className="personaje-popover-overlay" onClick={onClose}>
      <div
        className="personaje-popover-panel"
        role="dialog"
        aria-label={ficha?.canonical_name ?? "Información del Personaje"}
        onClick={(e) => e.stopPropagation()}
      >
        <button type="button" className="detalle-evento-cerrar" onClick={onClose} aria-label="Cerrar">
          ✕
        </button>

        {isLoading && <p className="vacio">Cargando ficha del personaje…</p>}
        {isError && <p className="vacio">No se pudo cargar la información del personaje.</p>}

        {ficha && (
          <>
            <div className="personaje-popover-cabecera">
              <span className="personaje-popover-avatar" aria-hidden="true">
                {iniciales(ficha.canonical_name)}
              </span>
              <div className="personaje-popover-nombre-grupo">
                <h2>{ficha.canonical_name}</h2>
                <p>{ficha.rol ?? (ficha.aliases.length > 0 ? `Alias: ${ficha.aliases.join(", ")}` : "Personaje")}</p>
              </div>
            </div>

            <div className="personaje-popover-seccion">
              <Prosa texto={ficha.retrato ?? ficha.description} className="prosa-retrato" />
            </div>

            {ficha.evolucion_personalidad.length > 0 && (
              <div className="personaje-popover-seccion">
                <h4>Evolución del personaje</h4>
                <div className="popover-evo-timeline-scroll">
                  <div className="popover-evo-timeline">
                    {ficha.evolucion_personalidad.map((snapshot, index) => (
                      <button
                        key={index}
                        type="button"
                        className={`popover-evo-nodo ${snapshotActivoIdx === index ? "activo" : ""}`}
                        onClick={() => setSnapshotActivoIdx(index)}
                        title={`Capítulo ${snapshot.chapter_number}`}
                      >
                        {snapshot.chapter_number}
                      </button>
                    ))}
                  </div>
                </div>
                {activeSnapshot && (
                  <div className="popover-evo-detalle">
                    <p style={{ margin: "0 0 0.5rem 0", fontWeight: 600, color: "white" }}>
                      Capítulo {activeSnapshot.chapter_number}: {activeSnapshot.summary}
                    </p>
                    {activeSnapshot.traits.length > 0 && (
                      <ul style={{ margin: 0, paddingLeft: "1.1rem", fontSize: "0.82rem", color: "var(--texto-suave)" }}>
                        {activeSnapshot.traits.map((trait, tIdx) => (
                          <li key={tIdx} style={{ marginBottom: "0.25rem" }}>
                            <strong>{trait.trait}</strong>: {trait.evidence_text}
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                )}
              </div>
            )}

            {/* Collapsible Section: Relations */}
            <div className="acordeon">
              <button
                type="button"
                className="acordeon-cabecera"
                onClick={() => setRelacionesAbiertas((v) => !v)}
              >
                <strong>Relaciones</strong>
                <span className="acordeon-badge">{ficha.relaciones.length}</span>
                <span className="acordeon-chevron" style={{ transform: relacionesAbiertas ? "rotate(90deg)" : "none" }}>
                  ▶
                </span>
              </button>
              {relacionesAbiertas && (
                <div className="acordeon-cuerpo-interior">
                  <ul className="lista-detallada" style={{ padding: "0 1.1rem 1.1rem" }}>
                    {ficha.relaciones.map((relacion) => (
                      <li key={relacion.id} style={{ fontSize: "0.85rem" }}>
                        <div className="lista-detallada-titulo">
                          <strong>{relacion.personaje_nombre}</strong>
                          <span className="etiqueta-tenue">{relacion.tipo_relacion}</span>
                        </div>
                        {relacion.descripcion && <p style={{ margin: "0.25rem 0 0 0", color: "var(--texto-suave)" }}>{relacion.descripcion}</p>}
                      </li>
                    ))}
                    {ficha.relaciones.length === 0 && <p className="vacio" style={{ padding: "1rem" }}>Sin relaciones conocidas.</p>}
                  </ul>
                </div>
              )}
            </div>

            {/* Collapsible Section: Involved Events */}
            <div className="acordeon">
              <button
                type="button"
                className="acordeon-cabecera"
                onClick={() => setEventosAbiertos((v) => !v)}
              >
                <strong>Eventos involucrados</strong>
                <span className="acordeon-badge">{ficha.eventos_principales.length}</span>
                <span className="acordeon-chevron" style={{ transform: eventosAbiertos ? "rotate(90deg)" : "none" }}>
                  ▶
                </span>
              </button>
              {eventosAbiertos && (
                <div className="acordeon-cuerpo-interior">
                  <ul className="lista-detallada" style={{ padding: "0 1.1rem 1.1rem" }}>
                    {ficha.eventos_principales.map((evento) => (
                      <li key={evento.event_id} style={{ fontSize: "0.85rem" }}>
                        <div className="lista-detallada-titulo">
                          <strong>Cap. {evento.chapter_number} — {evento.title}</strong>
                          <span className="etiqueta-tenue">{evento.role}</span>
                        </div>
                        {evento.relato && <p style={{ margin: "0.25rem 0 0 0", color: "var(--texto-suave)" }}>{evento.relato}</p>}
                      </li>
                    ))}
                    {ficha.eventos_principales.length === 0 && <p className="vacio" style={{ padding: "1rem" }}>Sin eventos conocidos.</p>}
                  </ul>
                </div>
              )}
            </div>

            <div className="ficha-acciones" style={{ margin: 0, textAlign: "right" }}>
              <Link to={`/libros/${bookId}/personajes/${characterId}`} className="enlace-boton" style={{ width: "100%", justifyContent: "center" }}>
                Ver ficha de personaje completa
              </Link>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
