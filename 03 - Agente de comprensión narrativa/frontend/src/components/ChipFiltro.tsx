import type { ReactNode } from "react";

interface Props {
  activo: boolean;
  onToggle: () => void;
  color?: string;
  children: ReactNode;
}

export function ChipFiltro({ activo, onToggle, color, children }: Props) {
  return (
    <button type="button" className={`chip-filtro ${activo ? "chip-filtro-activo" : ""}`} onClick={onToggle} aria-pressed={activo}>
      {color && <i style={{ background: color }} />}
      {children}
    </button>
  );
}
