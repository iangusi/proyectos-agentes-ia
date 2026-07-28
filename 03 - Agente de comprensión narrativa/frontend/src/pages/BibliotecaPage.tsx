import { useState } from "react";
import { Link } from "react-router-dom";
import { useLibros, useSubirLibro } from "../hooks/useLibros";

export function BibliotecaPage() {
  const { data: libros, isLoading } = useLibros();
  const subirLibro = useSubirLibro();
  const [archivo, setArchivo] = useState<File | null>(null);
  const [titulo, setTitulo] = useState("");
  const [autor, setAutor] = useState("");
  const [error, setError] = useState<string | null>(null);

  function subir() {
    if (!archivo || !titulo.trim()) {
      setError("Elige un archivo .txt y escribe un título.");
      return;
    }
    setError(null);
    const formData = new FormData();
    formData.append("archivo", archivo);
    formData.append("title", titulo);
    if (autor.trim()) formData.append("author", autor);

    subirLibro.mutate(formData, {
      onError: (e) => setError((e as Error).message),
      onSuccess: () => {
        setArchivo(null);
        setTitulo("");
        setAutor("");
      },
    });
  }

  return (
    <div className="pagina">
      <h1>Biblioteca</h1>

      <section className="tarjeta">
        <h2>Subir un libro nuevo</h2>
        <p className="ayuda">Solo archivos .txt en UTF-8, hasta 10MB, por ahora.</p>
        <div className="form-subir">
          <input type="file" accept=".txt" onChange={(e) => setArchivo(e.target.files?.[0] ?? null)} />
          <input type="text" placeholder="Título" value={titulo} onChange={(e) => setTitulo(e.target.value)} />
          <input type="text" placeholder="Autor (opcional)" value={autor} onChange={(e) => setAutor(e.target.value)} />
          <button onClick={subir} disabled={subirLibro.isPending}>
            {subirLibro.isPending ? "Subiendo…" : "Subir"}
          </button>
        </div>
        {error && <p className="error">{error}</p>}
      </section>

      <section>
        <h2>Tus libros</h2>
        {isLoading && <p>Cargando…</p>}
        <ul className="lista-libros">
          {libros?.map((libro) => (
            <li key={libro.id}>
              <Link to={libro.processing_status === "ready" ? `/libros/${libro.id}/linea-tiempo` : `/libros/${libro.id}/procesamiento`}>
                {libro.title}
                {libro.author ? ` — ${libro.author}` : ""}
              </Link>
              <span className={`estado estado-${libro.processing_status}`}>{libro.processing_status}</span>
            </li>
          ))}
          {libros?.length === 0 && <p className="vacio">Todavía no has subido ningún libro.</p>}
        </ul>
      </section>
    </div>
  );
}
