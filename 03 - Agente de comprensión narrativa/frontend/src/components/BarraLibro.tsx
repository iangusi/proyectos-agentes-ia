import { Link, NavLink, useParams } from "react-router-dom";
import { useLibro } from "../hooks/useLibros";
import { useFijarProgreso, useProgreso } from "../hooks/useProgreso";
import { SelectorProgresoLectura } from "./SelectorProgresoLectura";

export function BarraLibro() {
  const { bookId = "" } = useParams<{ bookId: string }>();
  const { data: libro } = useLibro(bookId);
  const { data: progreso } = useProgreso(bookId);
  const fijarProgreso = useFijarProgreso(bookId);

  if (!libro) return null;

  return (
    <header className="barra-libro">
      <div className="barra-libro-fila">
        <Link to="/" className="barra-libro-volver">
          ← Biblioteca
        </Link>
        <h1>{libro.title}</h1>
      </div>
      <nav className="barra-libro-nav">
        <NavLink to={`/libros/${bookId}/linea-tiempo`}>Línea de tiempo</NavLink>
        <NavLink to={`/libros/${bookId}/personajes`}>Personajes</NavLink>
        <NavLink to={`/libros/${bookId}/grafo`}>Grafo</NavLink>
        <NavLink to={`/libros/${bookId}/chat`}>Chat</NavLink>
      </nav>
      <SelectorProgresoLectura
        chapterCount={libro.chapter_count}
        value={progreso?.last_read_chapter ?? 0}
        disabled={fijarProgreso.isPending}
        onChange={(valor) => fijarProgreso.mutate(valor)}
      />
    </header>
  );
}
