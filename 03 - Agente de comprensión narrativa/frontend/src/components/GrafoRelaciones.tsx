import { useMemo, useRef, useState, type KeyboardEvent } from "react";
import {
  Background,
  Controls,
  Handle,
  MiniMap,
  NodeToolbar,
  Panel,
  Position,
  ReactFlow,
  type Edge,
  type Node,
  type NodeProps,
  type ReactFlowInstance,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { forceCenter, forceCollide, forceLink, forceManyBody, forceSimulation, type SimulationLinkDatum, type SimulationNodeDatum } from "d3-force";
import type { AristaGrafo, EventoTimeline, Grafo, NodoGrafo } from "../types/modelos";
import { Buscador } from "./Buscador";
import { ChipFiltro } from "./ChipFiltro";
import { EventoPopover } from "./EventoPopover";
import { PersonajePopoverGrafo } from "./PersonajePopoverGrafo";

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

const COLOR_POR_TIPO: Record<NodoGrafo["type"], string> = {
  character: "var(--acento)",
  location: "var(--serie-2)",
  event: "var(--serie-3)",
};

const ETIQUETA_TIPO: Record<NodoGrafo["type"], string> = {
  character: "Personaje",
  location: "Lugar",
  event: "Evento",
};

interface DatosNodo extends Record<string, unknown> {
  label: string;
  tipo: NodoGrafo["type"];
  grado: number;
  esVecino: boolean;
  atenuado: boolean;
}

type NodoPersonalizadoTipo = Node<DatosNodo, "personalizado">;

interface NodoSimulado extends SimulationNodeDatum {
  id: string;
}

interface EnlaceSimulado extends SimulationLinkDatum<NodoSimulado> {
  weight: number;
}

function calcularPosiciones(nodes: NodoGrafo[], edges: AristaGrafo[]): Map<string, { x: number; y: number }> {
  const simNodes: NodoSimulado[] = nodes.map((nodo) => ({ id: nodo.id }));
  const simLinks: EnlaceSimulado[] = edges.map((arista) => ({
    source: arista.source,
    target: arista.target,
    weight: arista.weight,
  }));

  const simulacion = forceSimulation(simNodes)
    .force("carga", forceManyBody().strength(-280))
    .force(
      "enlace",
      forceLink<NodoSimulado, EnlaceSimulado>(simLinks)
        .id((nodo) => nodo.id)
        .distance(130)
        .strength((enlace) => Math.min(1, (enlace.weight || 1) / 5)),
    )
    .force("colision", forceCollide(48))
    .force("centro", forceCenter(0, 0))
    .stop();

  for (let i = 0; i < 300; i += 1) simulacion.tick();

  const posiciones = new Map<string, { x: number; y: number }>();
  simNodes.forEach((nodo) => posiciones.set(nodo.id, { x: nodo.x ?? 0, y: nodo.y ?? 0 }));
  return posiciones;
}

const ESTILO_HANDLE_CENTRADO = {
  top: "50%",
  left: "50%",
  transform: "translate(-50%, -50%)",
  opacity: 0,
  pointerEvents: "none" as const,
};

function NodoPersonalizado({ data, selected }: NodeProps<NodoPersonalizadoTipo>) {
  const [hover, setHover] = useState(false);
  const tamano = 46 + Math.min(data.grado, 8) * 6;

  return (
    <div
      className={[
        "grafo-nodo",
        selected || data.esVecino ? "grafo-nodo-seleccionado" : "",
        data.atenuado ? "grafo-nodo-atenuado" : "",
      ]
        .filter(Boolean)
        .join(" ")}
      style={{ width: tamano, height: tamano, background: COLOR_POR_TIPO[data.tipo], padding: "0 6px" }}
      onMouseEnter={() => setHover(true)}
      onMouseLeave={() => setHover(false)}
    >
      <Handle type="target" position={Position.Top} style={ESTILO_HANDLE_CENTRADO} />
      <Handle type="source" position={Position.Bottom} style={ESTILO_HANDLE_CENTRADO} />
      <NodeToolbar isVisible={hover} position={Position.Top} className="grafo-tooltip">
        <strong>{data.label}</strong>
        {ETIQUETA_TIPO[data.tipo]} · {data.grado} conexión{data.grado === 1 ? "" : "es"}
      </NodeToolbar>
      <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{data.label}</span>
    </div>
  );
}

const NODE_TYPES = { personalizado: NodoPersonalizado };

interface Props {
  grafo: Grafo;
  resaltarId?: string | null;
  ultimoCapitulo?: number;
  eventos?: EventoTimeline[];
}

export function GrafoRelaciones({ grafo, resaltarId, ultimoCapitulo, eventos = [] }: Props) {
  const [seleccionado, setSeleccionado] = useState<string | null>(resaltarId ?? null);
  const [busqueda, setBusqueda] = useState("");
  const [tiposOcultos, setTiposOcultos] = useState<Set<NodoGrafo["type"]>>(new Set());
  const [personajeAbiertoId, setPersonajeAbiertoId] = useState<string | null>(null);
  const [eventoAbiertoId, setEventoAbiertoId] = useState<string | null>(null);
  const instanciaRef = useRef<ReactFlowInstance | null>(null);
  // Los nodos son arrastrables, y React Flow captura el puntero (`setPointerCapture`)
  // para eso — lo que en Chromium rompe el contador nativo de clicks (el segundo click
  // de un doble-click nunca llega con `detail: 2`, así que `onNodeDoubleClick` jamás
  // dispara). Se detecta el doble click a mano comparando el id y el tiempo del último
  // click simple, que sí llega de forma fiable en cada click.
  const ultimoClickRef = useRef<{ id: string; time: number } | null>(null);

  const eventosPorId = useMemo(() => new Map(eventos.map((evento) => [evento.event_id, evento])), [eventos]);
  const eventoAbierto = eventoAbiertoId ? eventosPorId.get(eventoAbiertoId) : undefined;

  const posiciones = useMemo(() => calcularPosiciones(grafo.nodes, grafo.edges), [grafo.nodes, grafo.edges]);

  const gradoPorId = useMemo(() => {
    const grados = new Map<string, number>();
    grafo.edges.forEach((arista) => {
      grados.set(arista.source, (grados.get(arista.source) ?? 0) + 1);
      grados.set(arista.target, (grados.get(arista.target) ?? 0) + 1);
    });
    return grados;
  }, [grafo.edges]);

  const vecinosDeSeleccionado = useMemo(() => {
    if (!seleccionado) return new Set<string>();
    const vecinos = new Set<string>();
    grafo.edges.forEach((arista) => {
      if (arista.source === seleccionado) vecinos.add(arista.target);
      if (arista.target === seleccionado) vecinos.add(arista.source);
    });
    return vecinos;
  }, [grafo.edges, seleccionado]);

  const nodosVisibles = useMemo(
    () => grafo.nodes.filter((nodo) => !tiposOcultos.has(nodo.type)),
    [grafo.nodes, tiposOcultos],
  );
  const idsVisibles = useMemo(() => new Set(nodosVisibles.map((nodo) => nodo.id)), [nodosVisibles]);

  const nodes: Node[] = useMemo(
    () =>
      nodosVisibles.map((nodo) => {
        const posicion = posiciones.get(nodo.id) ?? { x: 0, y: 0 };
        const esSeleccionado = nodo.id === seleccionado;
        const esVecino = vecinosDeSeleccionado.has(nodo.id);
        const atenuado = seleccionado !== null && !esSeleccionado && !esVecino;
        return {
          id: nodo.id,
          type: "personalizado",
          position: posicion,
          selected: esSeleccionado,
          data: { label: nodo.label, tipo: nodo.type, grado: gradoPorId.get(nodo.id) ?? 0, esVecino, atenuado },
        } satisfies Node<DatosNodo, "personalizado">;
      }),
    [nodosVisibles, posiciones, seleccionado, vecinosDeSeleccionado, gradoPorId],
  );

  const edges: Edge[] = useMemo(
    () =>
      grafo.edges
        .filter((arista) => idsVisibles.has(arista.source) && idsVisibles.has(arista.target))
        .map((arista, indice) => {
          const conectaConSeleccionado = seleccionado !== null && (arista.source === seleccionado || arista.target === seleccionado);
          const atenuada = seleccionado !== null && !conectaConSeleccionado;
          return {
            id: `${arista.source}-${arista.target}-${indice}`,
            source: arista.source,
            target: arista.target,
            type: "straight",
            label: conectaConSeleccionado ? arista.relation : undefined,
            style: {
              stroke: conectaConSeleccionado ? "var(--acento)" : "var(--borde)",
              strokeWidth: conectaConSeleccionado ? 2.5 : 1,
              opacity: atenuada ? 0.15 : 1,
            },
            labelStyle: { fill: "var(--texto)", fontSize: 11 },
            labelBgStyle: { fill: "var(--bg-elevado)" },
          } satisfies Edge;
        }),
    [grafo.edges, idsVisibles, seleccionado],
  );

  const VENTANA_DOBLE_CLICK_MS = 400;

  function alPresionarDobleClick(id: string, tipo: NodoGrafo["type"]) {
    if (tipo === "character") setPersonajeAbiertoId(id);
    else if (tipo === "event" && eventosPorId.has(id)) setEventoAbiertoId(id);
    // Los lugares no despliegan más información: el spec los deja fuera a propósito.
  }

  function manejarClickNodo(id: string, tipo: NodoGrafo["type"]) {
    const ahora = Date.now();
    const anterior = ultimoClickRef.current;
    if (anterior && anterior.id === id && ahora - anterior.time < VENTANA_DOBLE_CLICK_MS) {
      ultimoClickRef.current = null;
      alPresionarDobleClick(id, tipo);
      return;
    }
    ultimoClickRef.current = { id, time: ahora };
    setSeleccionado((actual) => (actual === id ? null : id));
  }

  function alternarTipo(tipo: NodoGrafo["type"]) {
    setTiposOcultos((actual) => {
      const siguiente = new Set(actual);
      if (siguiente.has(tipo)) siguiente.delete(tipo);
      else siguiente.add(tipo);
      return siguiente;
    });
  }

  function buscarYCentrar(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key !== "Enter" || !busqueda.trim()) return;
    const texto = busqueda.trim().toLowerCase();
    const encontrado = grafo.nodes.find((nodo) => nodo.label.toLowerCase().includes(texto));
    if (!encontrado) return;
    setSeleccionado(encontrado.id);
    instanciaRef.current?.fitView({ nodes: [{ id: encontrado.id }], duration: 400, maxZoom: 1.3 });
  }

  if (grafo.nodes.length === 0) {
    return <p className="vacio">Aún no hay nada que mostrar en el grafo con tu progreso de lectura actual.</p>;
  }

  return (
    <div className="grafo-lienzo-envoltura">
      <div className="grafo-lienzo">
        <ReactFlow
          nodes={nodes}
          edges={edges}
          nodeTypes={NODE_TYPES}
          onInit={(instancia) => {
            instanciaRef.current = instancia;
          }}
          onNodeClick={(_, nodo) => manejarClickNodo(nodo.id, (nodo.data as DatosNodo).tipo)}
          onPaneClick={() => setSeleccionado(null)}
          zoomOnDoubleClick={false}
          elevateNodesOnSelect={false}
          fitView
        >
          <Background />
          <Controls />
          <MiniMap pannable zoomable nodeColor={(nodo) => COLOR_POR_TIPO[(nodo.data as DatosNodo).tipo] ?? "#888"} />

          <Panel position="top-left" className="grafo-panel">
            <div onKeyDown={buscarYCentrar}>
              <Buscador value={busqueda} onChange={setBusqueda} placeholder="Buscar personaje, lugar o evento… (Enter)" />
            </div>
            <div className="chips-grupo">
              <ChipFiltro activo={!tiposOcultos.has("character")} onToggle={() => alternarTipo("character")} color="var(--acento)">
                Personajes
              </ChipFiltro>
              <ChipFiltro activo={!tiposOcultos.has("location")} onToggle={() => alternarTipo("location")} color="var(--serie-2)">
                Lugares
              </ChipFiltro>
              <ChipFiltro activo={!tiposOcultos.has("event")} onToggle={() => alternarTipo("event")} color="var(--serie-3)">
                Eventos
              </ChipFiltro>
            </div>
            <span className="grafo-ayuda-flotante">Arrastra para mover · rueda para zoom · click resalta conexiones · doble click abre el detalle</span>
          </Panel>
        </ReactFlow>
      </div>

      {personajeAbiertoId && (
        <PersonajePopoverGrafo
          bookId={grafo.book_id}
          characterId={personajeAbiertoId}
          ultimoCapitulo={ultimoCapitulo}
          onClose={() => setPersonajeAbiertoId(null)}
        />
      )}

      {eventoAbierto && (
        <div className="grafo-popup-overlay" onClick={() => setEventoAbiertoId(null)}>
          <div onClick={(e) => e.stopPropagation()}>
            <EventoPopover
              evento={eventoAbierto}
              relacionTemporal={formatearRelacionTemporal(eventoAbierto)}
              eventosParalelos={eventoAbierto.parallel_with
                .map((id) => eventosPorId.get(id))
                .filter((e): e is EventoTimeline => !!e)
                .map((e) => ({ event_id: e.event_id, title: e.title }))}
              onClose={() => setEventoAbiertoId(null)}
            />
          </div>
        </div>
      )}
    </div>
  );
}
