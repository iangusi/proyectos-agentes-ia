import { Link, useParams } from "react-router-dom";
import { useLibro, useProcesamiento } from "../hooks/useLibros";

export function ProcesamientoPage() {
  const { bookId = "" } = useParams<{ bookId: string }>();
  const { data: libro } = useLibro(bookId);
  const { data: pasos } = useProcesamiento(bookId, libro?.processing_status);

  if (!libro) return <p className="pagina">Cargando…</p>;

  return (
    <div className="pagina">
      <h1>Procesando: {libro.title}</h1>
      <p>
        Estado: <strong className={`estado estado-${libro.processing_status}`}>{libro.processing_status}</strong>
      </p>
      {libro.processing_status === "ready" && (
        <p>
          <Link to={`/libros/${libro.id}/linea-tiempo`}>Ver línea de tiempo →</Link>
        </p>
      )}
      {libro.processing_status === "error" && <p className="error">Algo falló durante el procesamiento. Revisa el paso marcado abajo.</p>}

      <ol className="lista-pasos">
        {pasos?.map((paso) => (
          <li key={paso.id} className={`paso paso-${paso.status}`}>
            <span className="paso-nombre">{paso.step_name}</span>
            <span className="paso-estado">{paso.status}</span>
            {paso.error_message && <span className="paso-error">{paso.error_message}</span>}
          </li>
        ))}
        {pasos?.length === 0 && <p className="vacio">Todavía no hay pasos registrados…</p>}
      </ol>
    </div>
  );
}
