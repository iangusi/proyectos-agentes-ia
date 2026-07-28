import { useMemo, useState } from "react";
import type { ResumenCapitulo } from "../types/modelos";
import { Acordeon } from "./Acordeon";
import { Buscador } from "./Buscador";
import { Prosa } from "./Prosa";

interface Props {
  capitulos: ResumenCapitulo[];
}

/** La historia contada capítulo a capítulo, junto al eje de eventos que la marca.
 *
 * Divulgación progresiva: cerrado se lee el relato breve —lo justo para seguir el hilo—, y al
 * desplegar aparece el capítulo contado entero. Sin apartados ni listas: el usuario pidió
 * explícitamente un relato, no una ficha de estudio.
 */
export function ResumenesCapitulos({ capitulos }: Props) {
  const [busqueda, setBusqueda] = useState("");

  const visibles = useMemo(() => {
    const texto = busqueda.trim().toLowerCase();
    if (!texto) return capitulos;
    return capitulos.filter((capitulo) =>
      [capitulo.chapter_title, capitulo.resumen_breve, capitulo.resumen_extenso]
        .filter(Boolean)
        .some((campo) => (campo as string).toLowerCase().includes(texto)),
    );
  }, [capitulos, busqueda]);

  if (capitulos.length === 0) {
    return (
      <section className="resumenes-capitulos">
        <h2>La historia, capítulo a capítulo</h2>
        <p className="vacio">
          Todavía no hay relatos de capítulo. Se generan durante el procesamiento del libro; si ya lo
          procesaste antes de que existieran, ejecuta <code>scripts/reingerir_libro.py</code>.
        </p>
      </section>
    );
  }

  return (
    <section className="resumenes-capitulos">
      <h2>La historia, capítulo a capítulo</h2>
      <p className="resumenes-intro">Solo hasta donde has leído. Despliega un capítulo para leerlo entero.</p>

      <div className="barra-herramientas">
        <Buscador value={busqueda} onChange={setBusqueda} placeholder="Buscar en la historia…" />
      </div>

      {visibles.length === 0 && <p className="vacio">Ningún capítulo coincide con la búsqueda.</p>}

      {visibles.map((capitulo) => (
        <Acordeon
          key={capitulo.chapter_id}
          titulo={`Cap. ${capitulo.chapter_number}${capitulo.chapter_title ? ` — ${capitulo.chapter_title}` : ""}`}
          subtitulo={capitulo.resumen_breve}
        >
          <Prosa texto={capitulo.resumen_extenso} className="prosa-resumen" />
        </Acordeon>
      ))}
    </section>
  );
}
