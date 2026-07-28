import { Link } from "react-router-dom";
import { useProgreso } from "../hooks/useProgreso";
import type { Libro } from "../types/modelos";

interface Props {
  libro: Libro;
}

/** Hash simple del id para variar el gradiente de portada entre libros sin necesitar
 * imágenes reales — el modelo de datos no tiene portadas. */
function tonoPortada(id: string): number {
  let hash = 0;
  for (let i = 0; i < id.length; i += 1) hash = (hash * 31 + id.charCodeAt(i)) % 360;
  return hash;
}

export function TarjetaLibro({ libro }: Props) {
  const { data: progreso } = useProgreso(libro.id);
  const porcentaje = libro.chapter_count > 0 ? Math.round(((progreso?.last_read_chapter ?? 0) / libro.chapter_count) * 100) : 0;
  const tono = tonoPortada(libro.id);
  const destino = libro.processing_status === "ready" ? `/libros/${libro.id}/linea-tiempo` : `/libros/${libro.id}/procesamiento`;

  return (
    <Link to={destino} className="tarjeta-libro">
      <div
        className="tarjeta-libro-portada"
        style={{ background: `linear-gradient(135deg, hsl(${tono}, 70%, 58%), hsl(${(tono + 45) % 360}, 65%, 42%))` }}
      >
        {libro.title.charAt(0).toUpperCase()}
      </div>
      <div className="tarjeta-libro-cuerpo">
        <div className="tarjeta-libro-titulo">{libro.title}</div>
        {libro.author && <div className="tarjeta-libro-autor">{libro.author}</div>}
        <span className={`estado estado-${libro.processing_status}`}>{libro.processing_status}</span>

        {libro.processing_status === "ready" && (
          <div className="tarjeta-libro-progreso">
            <div className="tarjeta-libro-progreso-etiqueta">
              <span>Progreso</span>
              <span>{porcentaje}%</span>
            </div>
            <div className="tarjeta-libro-progreso-pista">
              <div className="tarjeta-libro-progreso-barra" style={{ width: `${porcentaje}%` }} />
            </div>
          </div>
        )}
      </div>
    </Link>
  );
}
