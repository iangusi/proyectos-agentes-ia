import { useEffect, useMemo, useState } from "react";
import type { EventoTimeline, LineaTiempo } from "../types/modelos";
import { Buscador } from "./Buscador";
import { ChipFiltro } from "./ChipFiltro";
import { EventoPopover } from "./EventoPopover";
import { TooltipHover } from "./TooltipHover";

const PALETA_CAPITULOS = ["--cap-1", "--cap-2", "--cap-3", "--cap-4", "--cap-5", "--cap-6", "--cap-7", "--cap-8"];

/** Color por capítulo, puramente decorativo — el número de capítulo siempre se ve
 * también en texto (regla del eje, meta del popover), así que el color nunca es el
 * único portador del dato. Orden fijo validado con el skill dataviz: no reordenar
 * `PALETA_CAPITULOS` sin volver a correr el validador. */
function colorPorCapitulo(chapterNumber: number | null): string {
  if (chapterNumber === null) return "var(--acento)";
  const indice = ((chapterNumber - 1) % PALETA_CAPITULOS.length + PALETA_CAPITULOS.length) % PALETA_CAPITULOS.length;
  return `var(${PALETA_CAPITULOS[indice]})`;
}

const ETIQUETAS_RELACION_TEMPORAL: Record<string, string> = {
  antes_de: "antes de otro evento",
  despues_de: "después de otro evento",
  simultaneo: "simultáneo con otro evento",
  aproximado: "fecha aproximada",
  desconocido: "momento desconocido",
};

function formatearRelacionTemporal(evento: EventoTimeline): string {
  if (evento.tiempo_historia_estimado) return `Fecha estimada: ${evento.tiempo_historia_estimado}`;
  return ETIQUETAS_RELACION_TEMPORAL[evento.time_relation_type] ?? evento.time_relation_type;
}

function valorEvento(evento: EventoTimeline, orden: "narrativo" | "historia"): number {
  if (orden === "narrativo") return evento.orden_narrativo ?? evento.chapter_number ?? 0;
  return evento.chapter_number ?? evento.orden_narrativo ?? 0;
}

const ALTO_CARRIL = 56;
const PX_POR_UNIDAD = 90;
const PADDING_EJE = 32;

interface Props {
  data: LineaTiempo;
  orden: "narrativo" | "historia";
  onChangeOrden: (orden: "narrativo" | "historia") => void;
}

export function LineaTiempoLanes({ data, orden, onChangeOrden }: Props) {
  const [busqueda, setBusqueda] = useState("");
  const [personajeFiltro, setPersonajeFiltro] = useState("");
  const [soloRelevantes, setSoloRelevantes] = useState(false);
  const [carrilesOcultos, setCarrilesOcultos] = useState<Set<string>>(new Set());
  const [eventoAbiertoId, setEventoAbiertoId] = useState<string | null>(null);

  const eventosPorId = useMemo(() => {
    const mapa = new Map<string, EventoTimeline>();
    data.lanes.forEach((lane) => lane.events.forEach((evento) => mapa.set(evento.event_id, evento)));
    return mapa;
  }, [data.lanes]);

  const personajes = useMemo(() => {
    const nombres = new Set<string>();
    data.lanes.forEach((lane) => lane.events.forEach((evento) => evento.characters.forEach((nombre) => nombres.add(nombre))));
    return Array.from(nombres).sort();
  }, [data.lanes]);

  const { min, max } = useMemo(() => {
    const valores = data.lanes.flatMap((lane) => lane.events.map((evento) => valorEvento(evento, orden)));
    if (valores.length === 0) return { min: 0, max: 0 };
    return { min: Math.min(...valores), max: Math.max(...valores) };
  }, [data.lanes, orden]);

  const anchoTotal = Math.max(400, PADDING_EJE * 2 + (max - min) * PX_POR_UNIDAD);
  const posicionX = (valor: number) => (max === min ? anchoTotal / 2 : PADDING_EJE + ((valor - min) / (max - min)) * (anchoTotal - PADDING_EJE * 2));

  const marcas: { valor: number; x: number }[] = [];
  for (let v = Math.ceil(min); v <= Math.floor(max); v += 1) marcas.push({ valor: v, x: posicionX(v) });

  function coincideConFiltros(evento: EventoTimeline): boolean {
    if (soloRelevantes && evento.importance < 4) return false;
    if (personajeFiltro && !evento.characters.includes(personajeFiltro)) return false;
    if (busqueda.trim()) {
      const texto = busqueda.trim().toLowerCase();
      // También por el relato: ahora que los eventos se cuentan, buscar solo en el título dejaría
      // fuera lo que el lector recuerda de lo que pasó.
      const coincideTitulo = evento.title.toLowerCase().includes(texto);
      const coincideRelato = (evento.relato ?? "").toLowerCase().includes(texto);
      const coincidePersonaje = evento.characters.some((nombre) => nombre.toLowerCase().includes(texto));
      if (!coincideTitulo && !coincideRelato && !coincidePersonaje) return false;
    }
    return true;
  }

  function alternarCarril(id: string) {
    setCarrilesOcultos((actual) => {
      const siguiente = new Set(actual);
      if (siguiente.has(id)) siguiente.delete(id);
      else siguiente.add(id);
      return siguiente;
    });
  }

  useEffect(() => {
    if (!eventoAbiertoId) return;
    function alPresionarTecla(evento: globalThis.KeyboardEvent) {
      if (evento.key === "Escape") setEventoAbiertoId(null);
    }
    window.addEventListener("keydown", alPresionarTecla);
    return () => window.removeEventListener("keydown", alPresionarTecla);
  }, [eventoAbiertoId]);

  const carrilesVisibles = data.lanes.filter((lane) => !carrilesOcultos.has(lane.location_id ?? "sin-lugar"));
  const eventoAbierto = eventoAbiertoId ? eventosPorId.get(eventoAbiertoId) : undefined;
  const indiceCarrilAbierto = eventoAbierto
    ? carrilesVisibles.findIndex((lane) => lane.events.some((evento) => evento.event_id === eventoAbiertoId))
    : -1;

  const capitulosPresentes = useMemo(() => {
    const numeros = new Set<number>();
    data.lanes.forEach((lane) => lane.events.forEach((evento) => {
      if (evento.chapter_number !== null) numeros.add(evento.chapter_number);
    }));
    return Array.from(numeros).sort((a, b) => a - b);
  }, [data.lanes]);

  return (
    <div className="linea-tiempo">
      <div className="linea-tiempo-cuerpo">
        <div className="linea-tiempo-principal">
          {data.lanes.length === 0 && <p className="vacio">Aún no hay eventos visibles con tu progreso de lectura actual.</p>}

          {data.lanes.length > 0 && (
            <div className="linea-tiempo-lienzo">
              <div style={{ width: anchoTotal, position: "relative" }}>
                <div className="linea-tiempo-regla" style={{ width: anchoTotal }}>
                  {marcas.map((marca) => (
                    <span key={marca.valor} className="linea-tiempo-marca" style={{ left: marca.x }}>
                      {orden === "historia" ? `Cap. ${marca.valor}` : marca.valor}
                    </span>
                  ))}
                </div>

                <div className="linea-tiempo-carriles">
                  {carrilesVisibles.map((lane) => (
                    <div key={lane.location_id ?? "sin-lugar"} className="carril">
                      <div className="carril-etiqueta">{lane.location_name}</div>
                      <div className="carril-pista" style={{ width: anchoTotal }}>
                        {lane.events.map((evento) => {
                          const x = posicionX(valorEvento(evento, orden));
                          const oculto = !coincideConFiltros(evento);
                          const esParaleloDelAbierto = eventoAbiertoId !== null && evento.parallel_with.includes(eventoAbiertoId ?? "");
                          const esSeleccionado = evento.event_id === eventoAbiertoId || esParaleloDelAbierto;
                          const radio = 6 + (evento.importance - 1) * 2;
                          const grosorBorde = Math.min(5, 1 + evento.importance);
                          const color = colorPorCapitulo(evento.chapter_number);
                          return (
                            <TooltipHover
                              key={evento.event_id}
                              contenido={
                                <>
                                  <strong>{evento.title}</strong>
                                  <span className="hint-flotante-suave">{evento.location_name}</span>
                                  {evento.characters.length > 0 && (
                                    <span className="hint-flotante-suave">{evento.characters.join(", ")}</span>
                                  )}
                                </>
                              }
                            >
                              <button
                                type="button"
                                className={["marcador-evento", esSeleccionado ? "marcador-evento-seleccionado" : "", oculto ? "marcador-evento-atenuado" : ""]
                                  .filter(Boolean)
                                  .join(" ")}
                                style={{ left: x, width: radio * 2, height: radio * 2, borderWidth: grosorBorde, background: color }}
                                aria-label={evento.title}
                                onClick={() => setEventoAbiertoId((actual) => (actual === evento.event_id ? null : evento.event_id))}
                              />
                            </TooltipHover>
                          );
                        })}
                      </div>
                    </div>
                  ))}

                  {eventoAbierto &&
                    eventoAbierto.parallel_with.map((idParalelo) => {
                      const otro = eventosPorId.get(idParalelo);
                      if (!otro) return null;
                      const indiceOtro = carrilesVisibles.findIndex((lane) => lane.events.some((e) => e.event_id === idParalelo));
                      if (indiceOtro === -1 || indiceCarrilAbierto === -1) return null;
                      const xA = posicionX(valorEvento(eventoAbierto, orden));
                      const xB = posicionX(valorEvento(otro, orden));
                      const yA = indiceCarrilAbierto * ALTO_CARRIL + ALTO_CARRIL / 2;
                      const yB = indiceOtro * ALTO_CARRIL + ALTO_CARRIL / 2;
                      const top = Math.min(yA, yB);
                      const alto = Math.abs(yA - yB);
                      return (
                        <div
                          key={idParalelo}
                          className="conector-paralelo"
                          style={{ left: (xA + xB) / 2, top, height: alto || 2 }}
                        />
                      );
                    })}
                </div>
              </div>
            </div>
          )}

          {/* Fuera del lienzo a propósito: ese contenedor necesita `overflow: auto` para el scroll
              horizontal del eje, y recortaba el panel en cuanto el relato pasaba de dos líneas. */}
          {eventoAbierto && (
            <EventoPopover
              evento={eventoAbierto}
              relacionTemporal={formatearRelacionTemporal(eventoAbierto)}
              eventosParalelos={eventoAbierto.parallel_with
                .map((id) => eventosPorId.get(id))
                .filter((e): e is EventoTimeline => !!e)
                .map((e) => ({ event_id: e.event_id, title: e.title }))}
              onClose={() => setEventoAbiertoId(null)}
            />
          )}
        </div>

        <aside className="panel-lateral">
          <div className="panel-lateral-grupo">
            <h3>Ordenar</h3>
            <select value={orden} onChange={(e) => onChangeOrden(e.target.value as "narrativo" | "historia")}>
              <option value="narrativo">Orden narrativo (como lo lees)</option>
              <option value="historia">Tiempo de la historia</option>
            </select>
          </div>

          <div className="panel-lateral-grupo">
            <h3>Buscar y filtrar</h3>
            <div className="barra-herramientas">
              <Buscador value={busqueda} onChange={setBusqueda} placeholder="Buscar evento o personaje…" />
              <select value={personajeFiltro} onChange={(e) => setPersonajeFiltro(e.target.value)}>
                <option value="">Todos los personajes</option>
                {personajes.map((nombre) => (
                  <option key={nombre} value={nombre}>
                    {nombre}
                  </option>
                ))}
              </select>
              <ChipFiltro activo={soloRelevantes} onToggle={() => setSoloRelevantes((v) => !v)}>
                Solo relevantes (≥4)
              </ChipFiltro>
            </div>
          </div>

          <div className="panel-lateral-grupo">
            <h3>Lugares</h3>
            <div className="chips-grupo">
              {data.lanes.map((lane) => {
                const id = lane.location_id ?? "sin-lugar";
                return (
                  <ChipFiltro key={id} activo={!carrilesOcultos.has(id)} onToggle={() => alternarCarril(id)}>
                    {lane.location_name}
                  </ChipFiltro>
                );
              })}
            </div>
          </div>

          {capitulosPresentes.length > 0 && (
            <div className="panel-lateral-grupo">
              <h3>Capítulos</h3>
              <div className="capitulo-leyenda">
                {capitulosPresentes.map((numero) => (
                  <span key={numero} className="capitulo-leyenda-item">
                    <i className="capitulo-leyenda-punto" style={{ background: colorPorCapitulo(numero) }} />
                    Cap. {numero}
                  </span>
                ))}
              </div>
            </div>
          )}
        </aside>
      </div>
    </div>
  );
}
