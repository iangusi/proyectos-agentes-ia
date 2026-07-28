import type { EventoTimeline } from "../types/modelos";
import { Prosa } from "./Prosa";

interface EventoParalelo {
  event_id: string;
  title: string;
}

interface Props {
  evento: EventoTimeline;
  relacionTemporal: string;
  eventosParalelos: EventoParalelo[];
  onClose: () => void;
}

/** Qué pasó en este punto de la línea de tiempo, contado.
 *
 * Deliberadamente NO tiene apartados ("qué lo provoca", "qué cambia después", "por qué importa"):
 * eso convertía cada evento en una ficha técnica que el lector tenía que recomponer. El relato ya
 * trae la causa y la consecuencia hiladas, así que aquí solo hace falta situarlo —capítulo, lugar,
 * quién está— y dejar que se lea de corrido.
 *
 * Va DEBAJO del eje, no flotando sobre él: el contenedor de los carriles necesita `overflow: auto`
 * para el scroll horizontal, y eso recortaba cualquier panel más alto que un carril. Con el relato
 * dentro, un tooltip flotante se quedaba a media frase.
 */
export function EventoPopover({ evento, relacionTemporal, eventosParalelos, onClose }: Props) {
  const contexto = [
    evento.chapter_number !== null ? `Capítulo ${evento.chapter_number}` : null,
    evento.location_name,
  ]
    .filter(Boolean)
    .join(" · ");

  return (
    <div className="detalle-evento" role="dialog" aria-label={evento.title}>
      <button type="button" className="detalle-evento-cerrar" onClick={onClose} aria-label="Cerrar">
        ✕
      </button>

      <h3>{evento.title}</h3>
      <div className="detalle-evento-meta">
        <span>{contexto}</span>
        {evento.tiempo_historia_estimado && <span>{relacionTemporal}</span>}
      </div>

      <Prosa texto={evento.relato} className="prosa-relato" />

      {evento.participantes.length > 0 && (
        <div className="detalle-evento-fila">
          {evento.participantes.map((participante) => (
            <span key={participante.personaje_id} className="popover-chip-personaje">
              {participante.nombre}
            </span>
          ))}
        </div>
      )}

      {eventosParalelos.length > 0 && (
        <div className="detalle-evento-fila detalle-evento-paralelos">
          Mientras tanto: {eventosParalelos.map((paralelo) => paralelo.title).join(", ")}
        </div>
      )}
    </div>
  );
}
