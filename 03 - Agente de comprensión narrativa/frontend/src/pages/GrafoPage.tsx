import { useParams, useSearchParams } from "react-router-dom";
import { GrafoRelaciones } from "../components/GrafoRelaciones";
import { useGrafo } from "../hooks/useGrafo";
import { useProgreso } from "../hooks/useProgreso";
import { useLineaTiempo } from "../hooks/useTimeline";

export function GrafoPage() {
  const { bookId = "" } = useParams<{ bookId: string }>();
  const [searchParams] = useSearchParams();
  const { data: progreso } = useProgreso(bookId);
  const { data: grafo, isLoading } = useGrafo(bookId, progreso?.last_read_chapter);
  // El grafo no tiene un endpoint de evento individual: se reutiliza la línea de tiempo
  // (ya cacheada por React Query si el lector pasó por esa pantalla) para el popup de
  // doble-click sobre un nodo de evento.
  const { data: lineaTiempo } = useLineaTiempo(bookId, "narrativo", progreso?.last_read_chapter);
  const eventos = lineaTiempo?.lanes.flatMap((lane) => lane.events) ?? [];

  return (
    <div className="pagina pagina-ancha pagina-grafo">
      <h1>Grafo de relaciones</h1>
      {isLoading && <p>Cargando…</p>}
      {grafo && (
        <GrafoRelaciones
          grafo={grafo}
          resaltarId={searchParams.get("resaltar")}
          ultimoCapitulo={progreso?.last_read_chapter}
          eventos={eventos}
        />
      )}
    </div>
  );
}
