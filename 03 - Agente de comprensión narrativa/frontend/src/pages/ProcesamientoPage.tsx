import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useAgregarCapitulo, useLibro, useProcesamiento, useReintentarProcesamiento } from "../hooks/useLibros";

export function ProcesamientoPage() {
  const { bookId = "" } = useParams<{ bookId: string }>();
  const { data: libro } = useLibro(bookId);
  const { data: pasos } = useProcesamiento(bookId, libro?.processing_status);
  const reintentar = useReintentarProcesamiento(bookId);
  const agregarCapitulo = useAgregarCapitulo(bookId);
  const [archivoCapitulo, setArchivoCapitulo] = useState<File | null>(null);
  const [errorCapitulo, setErrorCapitulo] = useState<string | null>(null);

  if (!libro) return <p className="pagina">Cargando…</p>;

  function subirCapitulo() {
    if (!archivoCapitulo) {
      setErrorCapitulo("Elige un archivo .txt con el capítulo nuevo.");
      return;
    }
    setErrorCapitulo(null);
    const formData = new FormData();
    formData.append("archivo", archivoCapitulo);
    agregarCapitulo.mutate(formData, {
      onError: (e) => setErrorCapitulo((e as Error).message),
      onSuccess: () => setArchivoCapitulo(null),
    });
  }

  return (
    <div className="pagina">
      <h1>Procesando: {libro.title}</h1>
      <p>
        Estado: <strong className={`estado estado-${libro.processing_status}`}>{libro.processing_status}</strong>
      </p>
      {libro.processing_status === "ready" && (
        <>
          <p>
            <Link to={`/libros/${libro.id}/linea-tiempo`}>Ver línea de tiempo →</Link>
          </p>
          <section className="tarjeta">
            <h2>Agregar más capítulos</h2>
            <p className="ayuda">El texto nuevo se agrega al final del libro; lo ya procesado no se vuelve a tocar.</p>
            <div className="form-subir">
              <input type="file" accept=".txt" onChange={(e) => setArchivoCapitulo(e.target.files?.[0] ?? null)} />
              <button onClick={subirCapitulo} disabled={agregarCapitulo.isPending}>
                {agregarCapitulo.isPending ? "Subiendo…" : "Agregar capítulo"}
              </button>
            </div>
            {errorCapitulo && <p className="error">{errorCapitulo}</p>}
          </section>
        </>
      )}
      {libro.processing_status === "error" && (
        <div className="tarjeta">
          <p className="error">Algo falló durante el procesamiento. Revisa el paso marcado abajo.</p>
          <button onClick={() => reintentar.mutate()} disabled={reintentar.isPending}>
            {reintentar.isPending ? "Reintentando…" : "Reintentar"}
          </button>
        </div>
      )}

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
