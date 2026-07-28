import { Link } from "react-router-dom";
import { useFichaPersonaje } from "../hooks/usePersonajes";
import { Prosa } from "./Prosa";

interface Props {
  bookId: string;
  characterId: string;
  ultimoCapitulo: number | undefined;
  onClose: () => void;
}

/** Popup compacto de doble-click en un nodo de personaje del grafo: reutiliza el mismo
 * hook (`useFichaPersonaje`) que la ficha completa, pero solo muestra un resumen — el
 * link al final lleva a la ficha completa con todas las secciones. */
export function PersonajePopoverGrafo({ bookId, characterId, ultimoCapitulo, onClose }: Props) {
  const { data: ficha, isLoading, isError } = useFichaPersonaje(bookId, characterId, ultimoCapitulo);

  return (
    <div className="grafo-popup-overlay" onClick={onClose}>
      <div className="grafo-popup" role="dialog" aria-label={ficha?.canonical_name ?? "Personaje"} onClick={(e) => e.stopPropagation()}>
        <button type="button" className="grafo-popup-cerrar" onClick={onClose} aria-label="Cerrar">
          ✕
        </button>

        {isLoading && <p className="vacio">Cargando…</p>}
        {isError && <p className="vacio">Este personaje no existe todavía con tu progreso de lectura actual.</p>}

        {ficha && (
          <>
            <div className="grafo-popup-etiqueta">Personaje</div>
            <h3>{ficha.canonical_name}</h3>
            <Prosa texto={ficha.retrato ?? ficha.description} className="prosa-retrato" />

            {ficha.motivacion && (
              <div className="bloque-destacado">
                <h4>Qué quiere</h4>
                <Prosa texto={ficha.motivacion} />
              </div>
            )}

            {ficha.status_text && (
              <div className="bloque-destacado">
                <h4>Dónde está ahora</h4>
                <Prosa texto={ficha.status_text} />
              </div>
            )}

            <div className="ficha-acciones">
              <Link to={`/libros/${bookId}/personajes/${characterId}`} className="enlace-boton">
                Ver ficha completa
              </Link>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
