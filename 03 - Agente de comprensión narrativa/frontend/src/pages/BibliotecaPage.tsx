import { useMemo, useState } from "react";
import { Buscador } from "../components/Buscador";
import { TarjetaLibro } from "../components/TarjetaLibro";
import { useLibros, useSubirLibro } from "../hooks/useLibros";

export function BibliotecaPage() {
  const { data: libros, isLoading } = useLibros();
  const subirLibro = useSubirLibro();
  const [mostrarForm, setMostrarForm] = useState(false);
  const [archivo, setArchivo] = useState<File | null>(null);
  const [titulo, setTitulo] = useState("");
  const [autor, setAutor] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busqueda, setBusqueda] = useState("");

  const librosFiltrados = useMemo(() => {
    const texto = busqueda.trim().toLowerCase();
    if (!texto) return libros ?? [];
    return (libros ?? []).filter(
      (libro) => libro.title.toLowerCase().includes(texto) || (libro.author ?? "").toLowerCase().includes(texto),
    );
  }, [libros, busqueda]);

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
        setMostrarForm(false);
      },
    });
  }

  return (
    <div className="pagina">
      <div className="biblioteca-cabecera">
        <div>
          <h1>Mis libros</h1>
          <p className="ayuda" style={{ margin: 0 }}>Explora tus historias</p>
        </div>
        <Buscador value={busqueda} onChange={setBusqueda} placeholder="Buscar libro…" />
        <button type="button" className="boton-destacado" onClick={() => setMostrarForm((v) => !v)}>
          + Añadir libro
        </button>
      </div>

      {mostrarForm && (
        <section className="tarjeta">
          <h2>Subir un libro nuevo</h2>
          <p className="ayuda">Archivos .txt (UTF-8) o .epub, hasta 10MB, por ahora.</p>
          <div className="form-subir">
            <input type="file" accept=".txt,.epub" onChange={(e) => setArchivo(e.target.files?.[0] ?? null)} />
            <input type="text" placeholder="Título" value={titulo} onChange={(e) => setTitulo(e.target.value)} />
            <input type="text" placeholder="Autor (opcional)" value={autor} onChange={(e) => setAutor(e.target.value)} />
            <button onClick={subir} disabled={subirLibro.isPending}>
              {subirLibro.isPending ? "Subiendo…" : "Subir"}
            </button>
          </div>
          {error && <p className="error">{error}</p>}
        </section>
      )}

      {isLoading && <p>Cargando…</p>}
      <div className="grid-libros">
        {librosFiltrados.map((libro) => (
          <TarjetaLibro key={libro.id} libro={libro} />
        ))}
      </div>
      {libros?.length === 0 && <p className="vacio">Todavía no has subido ningún libro.</p>}
      {libros && libros.length > 0 && librosFiltrados.length === 0 && <p className="vacio">Ningún libro coincide con "{busqueda}".</p>}
    </div>
  );
}
