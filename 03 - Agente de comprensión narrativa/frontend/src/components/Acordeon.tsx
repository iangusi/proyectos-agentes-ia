import { useState, type ReactNode } from "react";

interface Props {
  titulo: string;
  /** Texto visible con el acordeón CERRADO, bajo la cabecera. Es la mitad "mínima" de la
   * divulgación progresiva: permite leer lo esencial sin desplegar nada. */
  subtitulo?: string | null;
  badge?: number;
  defaultOpen?: boolean;
  children: ReactNode;
}

export function Acordeon({ titulo, subtitulo, badge, defaultOpen = false, children }: Props) {
  const [abierto, setAbierto] = useState(defaultOpen);

  return (
    <div className={`acordeon ${abierto ? "acordeon-abierto" : ""}`}>
      <button type="button" className="acordeon-cabecera" onClick={() => setAbierto((valor) => !valor)} aria-expanded={abierto}>
        <span>{titulo}</span>
        {badge !== undefined && <span className="acordeon-badge">{badge}</span>}
        <span className="acordeon-chevron" aria-hidden="true">
          ›
        </span>
      </button>
      {subtitulo && <p className="acordeon-subtitulo">{subtitulo}</p>}
      <div className="acordeon-cuerpo">
        <div className="acordeon-cuerpo-interior">
          <div>{children}</div>
        </div>
      </div>
    </div>
  );
}
