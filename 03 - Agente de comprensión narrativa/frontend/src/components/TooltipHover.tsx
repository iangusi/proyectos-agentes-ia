import { useState, type ReactNode } from "react";

interface Props {
  contenido: ReactNode;
  children: ReactNode;
}

/** Tooltip de hover compacto que sigue al cursor, reutilizando la clase `.hint-flotante`
 * (ya existía en el CSS pero sin ningún componente que la usara). Pensado para
 * reemplazar el `title=` nativo del navegador en los marcadores de la línea de tiempo. */
export function TooltipHover({ contenido, children }: Props) {
  const [posicion, setPosicion] = useState<{ x: number; y: number } | null>(null);

  return (
    <span
      style={{ display: "contents" }}
      onMouseEnter={(e) => setPosicion({ x: e.clientX, y: e.clientY })}
      onMouseMove={(e) => setPosicion({ x: e.clientX, y: e.clientY })}
      onMouseLeave={() => setPosicion(null)}
    >
      {children}
      {posicion && (
        <div className="hint-flotante" style={{ left: posicion.x + 16, top: posicion.y + 16 }}>
          {contenido}
        </div>
      )}
    </span>
  );
}
