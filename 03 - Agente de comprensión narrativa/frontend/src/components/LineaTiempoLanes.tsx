import { useEffect, useMemo, useRef, useState } from "react";
import type { EventoTimeline, LineaTiempo } from "../types/modelos";
import { Buscador } from "./Buscador";
import { ChipFiltro } from "./ChipFiltro";
import { EventoPopover } from "./EventoPopover";
import { SelectorDesplegable } from "./SelectorDesplegable";
import { TooltipHover } from "./TooltipHover";
import { usePersonajes } from "../hooks/usePersonajes";

const PALETA_CAPITULOS = ["--cap-1", "--cap-2", "--cap-3", "--cap-4", "--cap-5", "--cap-6", "--cap-7", "--cap-8"];

/** Color por capítulo, puramente decorativo */
function colorPorCapitulo(chapterNumber: number | null): string {
  if (chapterNumber === null) return "var(--acento)";
  const indice = ((chapterNumber - 1) % PALETA_CAPITULOS.length + PALETA_CAPITULOS.length) % PALETA_CAPITULOS.length;
  return `var(${PALETA_CAPITULOS[indice]})`;
}

// Simple hash of a character name to give them a colored avatar
function tonoAvatar(nombre: string): number {
  let hash = 0;
  for (let i = 0; i < nombre.length; i += 1) hash = (hash * 31 + nombre.charCodeAt(i)) % 360;
  return hash;
}

function iniciales(nombre: string): string {
  return nombre
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((parte) => parte[0]?.toUpperCase())
    .join("");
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

const ALTO_CARRIL = 64;
const PX_POR_UNIDAD = 120; // Increased spacing for more breathing room
const PX_POR_UNIDAD_MIN = 48; // Espaciado mínimo legible antes de preferir scroll a seguir compactando
const PADDING_EJE = 60;   // Increased padding for visual aesthetics
const ANCHO_ETIQUETA_CARRIL = 150; // Debe coincidir con .carril-etiqueta en index.css

interface Props {
  data: LineaTiempo;
  orden: "narrativo" | "historia";
  onChangeOrden: (orden: "narrativo" | "historia") => void;
  bookId: string;
  ultimoCapitulo?: number;
  esVistaCapitulos?: boolean;
  onOpenPersonajePopup?: (characterId: string) => void;
}

export function LineaTiempoLanes({
  data,
  orden,
  onChangeOrden,
  bookId,
  ultimoCapitulo,
  esVistaCapitulos = false,
  onOpenPersonajePopup,
}: Props) {
  const [busqueda, setBusqueda] = useState("");
  const [personajesSeleccionados, setPersonajesSeleccionados] = useState<Set<string>>(new Set());
  const [soloRelevantes, setSoloRelevantes] = useState(false);
  const [carrilesOcultos, setCarrilesOcultos] = useState<Set<string>>(new Set());
  const [eventoAbiertoId, setEventoAbiertoId] = useState<string | null>(null);

  // Ancho real del contenedor visible, para achicar el canvas en tablet/móvil y evitar scroll horizontal forzado
  const lienzoRef = useRef<HTMLDivElement>(null);
  const [anchoDisponible, setAnchoDisponible] = useState<number | null>(null);
  useEffect(() => {
    const el = lienzoRef.current;
    if (!el) return;
    const observer = new ResizeObserver((entries) => {
      setAnchoDisponible(entries[0].contentRect.width);
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  // Fetch character list for popover mapping and list filters
  const { data: personajesApi } = usePersonajes(bookId, ultimoCapitulo);

  const nombreAIdMap = useMemo(() => {
    const mapa = new Map<string, string>();
    personajesApi?.forEach((p) => mapa.set(p.canonical_name, p.id));
    return mapa;
  }, [personajesApi]);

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

  const anchoComodo = Math.max(800, PADDING_EJE * 2 + (max - min) * PX_POR_UNIDAD);
  const anchoMinimoLegible = Math.max(320, PADDING_EJE * 2 + (max - min) * PX_POR_UNIDAD_MIN);
  const anchoAjustado = anchoDisponible !== null ? anchoDisponible - ANCHO_ETIQUETA_CARRIL : anchoComodo;
  const anchoTotal = Math.min(anchoComodo, Math.max(anchoMinimoLegible, anchoAjustado));
  const posicionX = (valor: number) => (max === min ? anchoTotal / 2 : PADDING_EJE + ((valor - min) / (max - min)) * (anchoTotal - PADDING_EJE * 2));

  const marcas: { valor: number; x: number }[] = [];
  for (let v = Math.ceil(min); v <= Math.floor(max); v += 1) marcas.push({ valor: v, x: posicionX(v) });

  function coincideConFiltros(evento: EventoTimeline): boolean {
    if (soloRelevantes && evento.importance < 4) return false;
    if (personajesSeleccionados.size > 0 && !evento.characters.some((nombre) => personajesSeleccionados.has(nombre))) return false;
    if (busqueda.trim()) {
      const texto = busqueda.trim().toLowerCase();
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

  function alternarPersonajeFiltro(nombre: string) {
    setPersonajesSeleccionados((actual) => {
      const siguiente = new Set(actual);
      if (siguiente.has(nombre)) siguiente.delete(nombre);
      else siguiente.add(nombre);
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

  // Compute the visible events in sorted chronological/narrative order for the Metro Line
  const eventosVisiblesOrdenados = useMemo(() => {
    const list: EventoTimeline[] = [];
    carrilesVisibles.forEach((lane) => {
      lane.events.forEach((evento) => {
        if (coincideConFiltros(evento)) {
          list.push(evento);
        }
      });
    });
    return list.sort((a, b) => valorEvento(a, orden) - valorEvento(b, orden));
  }, [carrilesVisibles, busqueda, personajesSeleccionados, soloRelevantes, orden]);

  // Calculate Bezier curves connecting consecutive visible nodes
  const metroLines = useMemo(() => {
    const lines: { d: string; color: string; id: string }[] = [];
    for (let i = 0; i < eventosVisiblesOrdenados.length - 1; i++) {
      const evA = eventosVisiblesOrdenados[i];
      const evB = eventosVisiblesOrdenados[i + 1];

      const xA = posicionX(valorEvento(evA, orden));
      const xB = posicionX(valorEvento(evB, orden));

      const idxA = carrilesVisibles.findIndex((l) => l.events.some((e) => e.event_id === evA.event_id));
      const idxB = carrilesVisibles.findIndex((l) => l.events.some((e) => e.event_id === evB.event_id));

      if (idxA === -1 || idxB === -1) continue;

      const yA = idxA * ALTO_CARRIL + ALTO_CARRIL / 2;
      const yB = idxB * ALTO_CARRIL + ALTO_CARRIL / 2;

      // Draw smooth Bezier diagonal or horizontal line between A and B
      const d = `M ${xA} ${yA} C ${(xA + xB) / 2} ${yA}, ${(xA + xB) / 2} ${yB}, ${xB} ${yB}`;
      const color = colorPorCapitulo(evB.chapter_number);

      lines.push({ d, color, id: `${evA.event_id}-${evB.event_id}` });
    }
    return lines;
  }, [eventosVisiblesOrdenados, carrilesVisibles, orden, min, max, anchoTotal]);

  return (
    <div className="linea-tiempo">
      <div className="linea-tiempo-cuerpo">
        <div className="linea-tiempo-principal">
          {data.lanes.length === 0 && <p className="vacio">Aún no hay eventos visibles con tu progreso de lectura actual.</p>}

          {data.lanes.length > 0 && (
            <div className="linea-tiempo-lienzo" ref={lienzoRef}>
              <div style={{ width: anchoTotal + ANCHO_ETIQUETA_CARRIL, position: "relative" }}>
                <div className="linea-tiempo-regla" style={{ width: anchoTotal + ANCHO_ETIQUETA_CARRIL }}>
                  <div className="linea-tiempo-regla-espaciador" />
                  <div className="linea-tiempo-regla-marcas" style={{ width: anchoTotal }}>
                    {marcas.map((marca) => (
                      <span key={marca.valor} className="linea-tiempo-marca" style={{ left: marca.x }}>
                        {esVistaCapitulos ? `Cap. ${marca.valor}` : (orden === "historia" ? `Cap. ${marca.valor}` : marca.valor)}
                      </span>
                    ))}
                  </div>
                </div>

                <div className="linea-tiempo-carriles">
                  {/* Metro Line SVG Background layer */}
                  <svg
                    className="metro-svg-background"
                    style={{
                      width: anchoTotal,
                      height: carrilesVisibles.length * ALTO_CARRIL,
                    }}
                  >
                    {metroLines.map((line) => (
                      <path
                        key={line.id}
                        d={line.d}
                        stroke={line.color}
                        strokeWidth={3}
                        className="metro-linea-path"
                      />
                    ))}
                  </svg>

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
                          const grosorBorde = Math.min(4, 1 + evento.importance);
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
                                style={{
                                  left: x,
                                  width: radio * 2,
                                  height: radio * 2,
                                  borderWidth: grosorBorde,
                                  borderColor: "var(--bg-alt)",
                                  background: color,
                                  color,
                                }}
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
                          style={{ left: (xA + xB) / 2 + ANCHO_ETIQUETA_CARRIL, top, height: alto || 2 }}
                        />
                      );
                    })}
                </div>
              </div>
            </div>
          )}

          {eventoAbierto && (
            <EventoPopover
              evento={eventoAbierto}
              relacionTemporal={formatearRelacionTemporal(eventoAbierto)}
              eventosParalelos={eventoAbierto.parallel_with
                .map((id) => eventosPorId.get(id))
                .filter((e): e is EventoTimeline => !!e)
                .map((e) => ({ event_id: e.event_id, title: e.title }))}
              onClose={() => setEventoAbiertoId(null)}
              onOpenPersonajePopup={onOpenPersonajePopup}
            />
          )}
        </div>

        <aside className="panel-lateral">
          <div className="panel-lateral-grupo">
            <h3>Ordenar por</h3>
            {esVistaCapitulos ? (
              <p style={{ margin: 0, fontSize: "0.85rem", color: "var(--texto-suave)", fontWeight: 600 }}>
                Orden de capítulos (menor a mayor)
              </p>
            ) : (
              <SelectorDesplegable
                valor={orden}
                opciones={[
                  { valor: "narrativo", etiqueta: "Narrado en el libro" },
                  { valor: "historia", etiqueta: "Mundo (cronológico)" },
                ]}
                onChange={(v) => onChangeOrden(v as "narrativo" | "historia")}
                ariaLabel="Ordenar por"
              />
            )}
          </div>

          <div className="panel-lateral-grupo">
            <h3>Buscar</h3>
            <Buscador value={busqueda} onChange={setBusqueda} placeholder="Buscar por título o texto…" />
            <div style={{ marginTop: "0.25rem" }}>
              <ChipFiltro activo={soloRelevantes} onToggle={() => setSoloRelevantes((v) => !v)}>
                Solo relevantes (≥4)
              </ChipFiltro>
            </div>
          </div>

          <div className="panel-lateral-grupo">
            <h3>Filtrar por personajes</h3>
            <div className="filtro-lista">
              {personajes.map((nombre) => {
                const isChecked = personajesSeleccionados.has(nombre);
                const charId = nombreAIdMap.get(nombre);
                const colorTone = tonoAvatar(nombre);
                return (
                  <div key={nombre} className="filtro-item">
                    <label className="filtro-item-meta" style={{ cursor: "pointer" }}>
                      <input
                        type="checkbox"
                        className="filtro-item-checkbox"
                        checked={isChecked}
                        onChange={() => alternarPersonajeFiltro(nombre)}
                      />
                      <span
                        className="filtro-avatar"
                        style={{ background: `hsl(${colorTone}, 65%, 45%)` }}
                      >
                        {iniciales(nombre)}
                      </span>
                      <span className="filtro-item-nombre" title={nombre}>
                        {nombre}
                      </span>
                    </label>
                    {charId && onOpenPersonajePopup && (
                      <button
                        type="button"
                        className="filtro-btn-info"
                        onClick={() => onOpenPersonajePopup(charId)}
                        title={`Ver información de ${nombre}`
                        }
                      >!
                      </button>
                    )}
                  </div>
                );
              })}
            </div>
            {personajes.length > 0 && personajesSeleccionados.size > 0 && (
              <button
                type="button"
                className="boton-secundario"
                style={{ padding: "0.35rem 0.75rem", fontSize: "0.78rem" }}
                onClick={() => setPersonajesSeleccionados(new Set())}
              >
                Limpiar filtros
              </button>
            )}
          </div>

          <div className="panel-lateral-grupo">
            <h3>Filtrar por lugares</h3>
            <div className="filtro-lista">
              {data.lanes.map((lane) => {
                const id = lane.location_id ?? "sin-lugar";
                const isVisible = !carrilesOcultos.has(id);
                return (
                  <div key={id} className="filtro-item">
                    <label className="filtro-item-meta" style={{ cursor: "pointer", width: "100%" }}>
                      <input
                        type="checkbox"
                        className="filtro-item-checkbox"
                        checked={isVisible}
                        onChange={() => alternarCarril(id)}
                      />
                      <span className="filtro-item-nombre" style={{ fontSize: "0.85rem" }} title={lane.location_name}>
                        📍 {lane.location_name}
                      </span>
                    </label>
                  </div>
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
