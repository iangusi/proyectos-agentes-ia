import { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useClickFuera } from "../hooks/useClickFuera";
import { useEliminarLibro, useReintentarProcesamiento } from "../hooks/useLibros";
import type { Libro } from "../types/modelos";
import { IconoLibro, IconoPapelera, IconoReintentar } from "./icons";

interface Props {
  libro: Libro;
}

const ESTADOS_BORRABLES = new Set(["ready", "error"]);

/** Menú contextual "⋮" de una tarjeta de libro: reintentar procesamiento, agregar capítulos y
 * eliminar el libro (con confirmación de dos pasos, sin componente de modal nuevo). */
export function MenuOpcionesLibro({ libro }: Props) {
  const [abierto, setAbierto] = useState(false);
  const [confirmandoEliminar, setConfirmandoEliminar] = useState(false);
  const contenedorRef = useRef<HTMLDivElement>(null);
  const navigate = useNavigate();
  const reintentar = useReintentarProcesamiento(libro.id);
  const eliminar = useEliminarLibro();

  function cerrar() {
    setAbierto(false);
    setConfirmandoEliminar(false);
  }

  useClickFuera(contenedorRef, cerrar, abierto);

  function alAbrirCerrar(e: React.MouseEvent) {
    e.preventDefault();
    e.stopPropagation();
    setAbierto((v) => !v);
    setConfirmandoEliminar(false);
  }

  function alReintentar(e: React.MouseEvent) {
    e.preventDefault();
    e.stopPropagation();
    reintentar.mutate();
    cerrar();
  }

  function alAgregarCapitulos(e: React.MouseEvent) {
    e.preventDefault();
    e.stopPropagation();
    cerrar();
    navigate(`/libros/${libro.id}/procesamiento`);
  }

  function alEliminar(e: React.MouseEvent) {
    e.preventDefault();
    e.stopPropagation();
    if (!confirmandoEliminar) {
      setConfirmandoEliminar(true);
      return;
    }
    eliminar.mutate(libro.id);
    cerrar();
  }

  const puedeEliminar = ESTADOS_BORRABLES.has(libro.processing_status);

  return (
    <div className="tarjeta-libro-menu-contenedor" ref={contenedorRef}>
      <button type="button" className="tarjeta-libro-opciones" onClick={alAbrirCerrar} aria-label="Opciones">
        ⋮
      </button>

      {abierto && (
        <ul className="tarjeta-libro-menu">
          {libro.processing_status === "error" && (
            <li>
              <button type="button" className="tarjeta-libro-menu-opcion" onClick={alReintentar} disabled={reintentar.isPending}>
                <IconoReintentar size={16} />
                <span>{reintentar.isPending ? "Reintentando…" : "Reintentar"}</span>
              </button>
            </li>
          )}
          {libro.processing_status === "ready" && (
            <li>
              <button type="button" className="tarjeta-libro-menu-opcion" onClick={alAgregarCapitulos}>
                <IconoLibro size={16} />
                <span>Agregar capítulos</span>
              </button>
            </li>
          )}
          <li>
            <button
              type="button"
              className="tarjeta-libro-menu-opcion tarjeta-libro-menu-opcion-peligro"
              onClick={alEliminar}
              disabled={!puedeEliminar || eliminar.isPending}
              title={puedeEliminar ? undefined : "Espera a que termine el procesamiento para poder eliminar el libro"}
            >
              <IconoPapelera size={16} />
              <span>{confirmandoEliminar ? "¿Seguro? Confirmar" : "Eliminar libro"}</span>
            </button>
          </li>
        </ul>
      )}
    </div>
  );
}
