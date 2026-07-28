import { Link, NavLink, useParams } from "react-router-dom";
import { IconoChat, IconoFlechaAtras, IconoGrafo, IconoLineaTiempo, IconoPersonajes } from "./icons";

const SECCIONES = [
  { to: "linea-tiempo", label: "Línea de tiempo", Icono: IconoLineaTiempo },
  { to: "personajes", label: "Personajes", Icono: IconoPersonajes },
  { to: "grafo", label: "Grafo", Icono: IconoGrafo },
  { to: "chat", label: "Chat", Icono: IconoChat },
];

export function SidebarLibro() {
  const { bookId = "" } = useParams<{ bookId: string }>();

  return (
    <nav className="sidebar-libro" aria-label="Navegación del libro">
      <Link to="/" className="sidebar-libro-volver" aria-label="Volver a la biblioteca">
        <IconoFlechaAtras />
      </Link>
      <div className="sidebar-libro-nav">
        {SECCIONES.map(({ to, label, Icono }) => (
          <NavLink key={to} to={`/libros/${bookId}/${to}`} className="sidebar-libro-link">
            <Icono />
            <span className="sidebar-libro-link-etiqueta">{label}</span>
          </NavLink>
        ))}
      </div>
    </nav>
  );
}
