import { useRef, useState } from "react";
import { useClickFuera } from "../hooks/useClickFuera";

interface Opcion {
  valor: string;
  etiqueta: string;
}

interface Props {
  valor: string;
  opciones: Opcion[];
  onChange: (valor: string) => void;
  ariaLabel?: string;
}

export function SelectorDesplegable({ valor, opciones, onChange, ariaLabel }: Props) {
  const [abierto, setAbierto] = useState(false);
  const [indiceResaltado, setIndiceResaltado] = useState(0);
  const contenedorRef = useRef<HTMLDivElement>(null);
  const botonRef = useRef<HTMLButtonElement>(null);

  const indiceSeleccionado = opciones.findIndex((o) => o.valor === valor);
  const opcionSeleccionada = opciones[indiceSeleccionado];

  function cerrar() {
    setAbierto(false);
  }

  useClickFuera(contenedorRef, cerrar, abierto);

  function abrir() {
    setIndiceResaltado(indiceSeleccionado >= 0 ? indiceSeleccionado : 0);
    setAbierto(true);
  }

  function elegir(opcion: Opcion) {
    onChange(opcion.valor);
    cerrar();
    botonRef.current?.focus();
  }

  function alPresionarTeclaBoton(evento: React.KeyboardEvent) {
    if (!abierto) {
      if (evento.key === "ArrowDown" || evento.key === "ArrowUp" || evento.key === "Enter" || evento.key === " ") {
        evento.preventDefault();
        abrir();
      }
      return;
    }
    if (evento.key === "ArrowDown") {
      evento.preventDefault();
      setIndiceResaltado((i) => Math.min(i + 1, opciones.length - 1));
    } else if (evento.key === "ArrowUp") {
      evento.preventDefault();
      setIndiceResaltado((i) => Math.max(i - 1, 0));
    } else if (evento.key === "Enter" || evento.key === " ") {
      evento.preventDefault();
      elegir(opciones[indiceResaltado]);
    } else if (evento.key === "Escape") {
      evento.preventDefault();
      cerrar();
    } else if (evento.key === "Tab") {
      cerrar();
    }
  }

  return (
    <div className="selector-desplegable" ref={contenedorRef}>
      <button
        type="button"
        ref={botonRef}
        className="selector-desplegable-boton"
        role="combobox"
        aria-haspopup="listbox"
        aria-expanded={abierto}
        aria-label={ariaLabel}
        onClick={() => (abierto ? cerrar() : abrir())}
        onKeyDown={alPresionarTeclaBoton}
      >
        <span>{opcionSeleccionada?.etiqueta ?? ""}</span>
        <span className={`selector-desplegable-chevron ${abierto ? "selector-desplegable-chevron-abierto" : ""}`}>▾</span>
      </button>

      {abierto && (
        <ul className="selector-desplegable-menu" role="listbox">
          {opciones.map((opcion, indice) => {
            const seleccionada = opcion.valor === valor;
            const resaltada = indice === indiceResaltado;
            return (
              <li
                key={opcion.valor}
                role="option"
                aria-selected={seleccionada}
                className={["selector-desplegable-opcion", resaltada ? "selector-desplegable-opcion-resaltada" : ""]
                  .filter(Boolean)
                  .join(" ")}
                onMouseEnter={() => setIndiceResaltado(indice)}
                onClick={() => elegir(opcion)}
              >
                {opcion.etiqueta}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
