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
  onOpenPersonajePopup?: (characterId: string) => void;
}

export function EventoPopover({
  evento,
  relacionTemporal,
  eventosParalelos,
  onClose,
  onOpenPersonajePopup,
}: Props) {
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

      <h3 style={{ paddingRight: "1.5rem" }}>{evento.title}</h3>
      <div className="detalle-evento-meta">
        <span>{contexto}</span>
        {evento.tiempo_historia_estimado && <span>{relacionTemporal}</span>}
      </div>

      <Prosa texto={evento.relato} className="prosa-relato" />

      {evento.participantes.length > 0 && (
        <div className="detalle-evento-fila">
          {evento.participantes.map((participante) => (
            <button
              key={participante.personaje_id}
              type="button"
              className="popover-chip-personaje"
              onClick={() => onOpenPersonajePopup?.(participante.personaje_id)}
              title={`Ver ficha de ${participante.nombre}`}
            >
              {participante.nombre}
            </button>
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
