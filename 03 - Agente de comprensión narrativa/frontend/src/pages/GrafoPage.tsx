import { useParams, useSearchParams } from "react-router-dom";
import { GrafoRelaciones } from "../components/GrafoRelaciones";
import { useGrafo } from "../hooks/useGrafo";
import { useProgreso } from "../hooks/useProgreso";

export function GrafoPage() {
  const { bookId = "" } = useParams<{ bookId: string }>();
  const [searchParams] = useSearchParams();
  const { data: progreso } = useProgreso(bookId);
  const { data: grafo, isLoading } = useGrafo(bookId, progreso?.last_read_chapter);

  return (
    <div className="pagina pagina-ancha">
      <h1>Grafo de relaciones</h1>
      {isLoading && <p>Cargando…</p>}
      {grafo && <GrafoRelaciones grafo={grafo} resaltarId={searchParams.get("resaltar")} />}
    </div>
  );
}
