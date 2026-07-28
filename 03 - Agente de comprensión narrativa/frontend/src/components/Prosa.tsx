interface Props {
  texto: string | null | undefined;
  className?: string;
}

/** Renderiza texto largo del LLM como párrafos reales.
 *
 * El backend devuelve prosa de varios párrafos separados por líneas en blanco; metida en un solo
 * <p> se lee como un muro. No es markdown ni HTML: se parte por "\n\n" y punto, sin dependencias
 * ni dangerouslySetInnerHTML.
 */
export function Prosa({ texto, className }: Props) {
  if (!texto) return null;
  const parrafos = texto
    .split(/\n\s*\n/)
    .map((parrafo) => parrafo.trim())
    .filter(Boolean);

  if (parrafos.length === 0) return null;

  return (
    <div className={className ? `prosa ${className}` : "prosa"}>
      {parrafos.map((parrafo, indice) => (
        <p key={indice}>{parrafo}</p>
      ))}
    </div>
  );
}
