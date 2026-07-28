import { useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Buscador } from "../components/Buscador";
import { usePersonajes } from "../hooks/usePersonajes";
import { useProgreso } from "../hooks/useProgreso";

function iniciales(nombre: string): string {
  return nombre
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((parte) => parte[0]?.toUpperCase())
    .join("");
}

export function PersonajesPage() {
  const { bookId = "" } = useParams<{ bookId: string }>();
  const { data: progreso } = useProgreso(bookId);
  const { data: personajes, isLoading } = usePersonajes(bookId, progreso?.last_read_chapter);
  const [busqueda, setBusqueda] = useState("");

  const personajesFiltrados = useMemo(() => {
    const texto = busqueda.trim().toLowerCase();
    if (!texto) return personajes ?? [];
    return (personajes ?? []).filter((personaje) => personaje.canonical_name.toLowerCase().includes(texto));
  }, [personajes, busqueda]);

  return (
    <div className="pagina">
      <h1>Personajes</h1>
      {isLoading && <p>Cargando…</p>}
      {personajes && personajes.length > 0 && (
        <div className="barra-herramientas">
          <Buscador value={busqueda} onChange={setBusqueda} placeholder="Buscar personaje…" />
        </div>
      )}
      <br/>
      <ul className="lista-personajes">
        {personajesFiltrados.map((personaje) => (
          <Link to={`/libros/${bookId}/personajes/${personaje.id}`}>
          <li key={personaje.id}>
              <div className="personaje-fila">
              <span className="personaje-avatar" aria-hidden="true">
                {iniciales(personaje.canonical_name)}
              </span>
              {personaje.canonical_name}
              </div>
            
            <span className="personaje-meta">
              apareció en cap. {personaje.first_appearance_chapter_number ?? "?"} · visto hasta cap. {personaje.last_seen_chapter_number}
            </span>
          </li>
          </Link>
        ))}
      </ul>
      {personajes?.length === 0 && <p className="vacio">Aún no hay personajes visibles con tu progreso de lectura actual.</p>}
      {personajes && personajes.length > 0 && personajesFiltrados.length === 0 && (
        <p className="vacio">Ningún personaje coincide con "{busqueda}".</p>
      )}
    </div>
  );
}
