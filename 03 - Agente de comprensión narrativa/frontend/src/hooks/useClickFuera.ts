import { useEffect } from "react";
import type { RefObject } from "react";

/** Cierra un menú/popover al hacer click fuera del elemento referenciado por `ref`. */
export function useClickFuera(ref: RefObject<HTMLElement | null>, onClickFuera: () => void, activo: boolean) {
  useEffect(() => {
    if (!activo) return;
    function alHacerClick(evento: MouseEvent) {
      if (ref.current && !ref.current.contains(evento.target as Node)) onClickFuera();
    }
    document.addEventListener("mousedown", alHacerClick);
    return () => document.removeEventListener("mousedown", alHacerClick);
  }, [ref, onClickFuera, activo]);
}
