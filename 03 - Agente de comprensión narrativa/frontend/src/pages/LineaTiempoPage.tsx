import { useState, useMemo } from "react";
import { useParams } from "react-router-dom";
import { LineaTiempoLanes } from "../components/LineaTiempoLanes";
import { PersonajePopover } from "../components/PersonajePopover";
import { useProgreso } from "../hooks/useProgreso";
import { useLineaTiempo, useResumenesCapitulo } from "../hooks/useTimeline";
import type { LineaTiempo, EventoTimeline, LaneTimeline, ParticipanteEvento } from "../types/modelos";

export function LineaTiempoPage() {
  const { bookId = "" } = useParams<{ bookId: string }>();
  const { data: progreso } = useProgreso(bookId);
  const [orden, setOrden] = useState<"narrativo" | "historia">("narrativo");
  const [vista, setVista] = useState<"escenas" | "capitulos">("escenas");
  const [personajePopupId, setPersonajePopupId] = useState<string | null>(null);

  const { data, isLoading } = useLineaTiempo(bookId, orden, progreso?.last_read_chapter);
  const { data: resumenes } = useResumenesCapitulo(bookId, progreso?.last_read_chapter);

  // Construct synthetic timeline data for Chapter view
  const capitulosData = useMemo<LineaTiempo | null>(() => {
    if (!data || !resumenes) return null;

    // 1. Gather all scenes by chapter to find locations and characters
    const escenasPorCapitulo = new Map<number, EventoTimeline[]>();
    data.lanes.forEach((lane) => {
      lane.events.forEach((evento) => {
        if (evento.chapter_number !== null) {
          const list = escenasPorCapitulo.get(evento.chapter_number) ?? [];
          list.push(evento);
          escenasPorCapitulo.set(evento.chapter_number, list);
        }
      });
    });

    // 2. Create synthetic events representing each chapter
    const eventosSinteticos: EventoTimeline[] = resumenes.capitulos.map((c) => {
      const escenas = escenasPorCapitulo.get(c.chapter_number) ?? [];
      
      // Find the primary location
      let locName = "Sin lugar";
      if (escenas.length > 0) {
        const locCounts = new Map<string, number>();
        escenas.forEach((e) => {
          locCounts.set(e.location_name, (locCounts.get(e.location_name) ?? 0) + 1);
        });
        let maxCount = 0;
        for (const [name, count] of locCounts.entries()) {
          if (count > maxCount) {
            maxCount = count;
            locName = name;
          }
        }
      }

      // Gather characters and participants
      const charsSet = new Set<string>();
      const partsMap = new Map<string, ParticipanteEvento>();
      escenas.forEach((e) => {
        e.characters.forEach((ch) => charsSet.add(ch));
        e.participantes.forEach((p) => partsMap.set(p.personaje_id, p));
      });

      return {
        event_id: `capitulo-${c.chapter_number}`,
        orden_narrativo: c.chapter_number,
        chapter_number: c.chapter_number,
        chapter_title: c.chapter_title,
        scene_id: null,
        title: `Cap. ${c.chapter_number}${c.chapter_title ? `: ${c.chapter_title}` : ""}`,
        relato: c.resumen_extenso || c.resumen_breve || "Sin resumen disponible.",
        location_name: locName,
        characters: Array.from(charsSet),
        participantes: Array.from(partsMap.values()),
        importance: 4,
        time_relation_type: "desconocido",
        tiempo_historia_estimado: null,
        parallel_with: [],
      };
    });

    // 3. Group synthetic events by location into lanes
    const lanesMap = new Map<string, { location_name: string; events: EventoTimeline[] }>();
    eventosSinteticos.forEach((ev) => {
      const key = ev.location_name;
      const lane = lanesMap.get(key) ?? { location_name: key, events: [] };
      lane.events.push(ev);
      lanesMap.set(key, lane);
    });

    const lanes: LaneTimeline[] = Array.from(lanesMap.entries()).map(([name, val]) => ({
      location_id: name.toLowerCase().replace(/\s+/g, "-"),
      location_name: name,
      events: val.events.sort((a, b) => (a.chapter_number ?? 0) - (b.chapter_number ?? 0)),
    }));

    return {
      book_id: data.book_id,
      ultimo_capitulo_permitido: data.ultimo_capitulo_permitido,
      lanes,
    };
  }, [data, resumenes]);

  return (
    <div className="pagina pagina-ancha">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", flexWrap: "wrap", gap: "1rem", marginBottom: "1.5rem" }}>
        <div>
          <h1>Línea de tiempo global</h1>
          <p className="ayuda" style={{ margin: 0 }}>Explora de forma visual el transcurso de los hechos</p>
        </div>
        
        {/* Toggle between scenes and chapters metro line */}
        <div className="pestañas-vista">
          <button
            type="button"
            className={vista === "escenas" ? "activo" : ""}
            onClick={() => {
              setVista("escenas");
              setOrden("narrativo"); // Reset to narrative when switching
            }}
          >
            Escenas
          </button>
          <button
            type="button"
            className={vista === "capitulos" ? "activo" : ""}
            onClick={() => {
              setVista("capitulos");
              setOrden("narrativo"); // Chapter view only has narrative order
            }}
          >
            Capítulos
          </button>
        </div>
      </div>

      {isLoading && <p>Cargando línea de tiempo…</p>}
      
      {vista === "escenas" && data && (
        <LineaTiempoLanes
          data={data}
          orden={orden}
          onChangeOrden={setOrden}
          bookId={bookId}
          ultimoCapitulo={progreso?.last_read_chapter}
          esVistaCapitulos={false}
          onOpenPersonajePopup={setPersonajePopupId}
        />
      )}

      {vista === "capitulos" && capitulosData && (
        <LineaTiempoLanes
          data={capitulosData}
          orden="narrativo"
          onChangeOrden={() => {}} // No-op since chapters order is fixed
          bookId={bookId}
          ultimoCapitulo={progreso?.last_read_chapter}
          esVistaCapitulos={true}
          onOpenPersonajePopup={setPersonajePopupId}
        />
      )}

      {/* Global character popover */}
      {personajePopupId && (
        <PersonajePopover
          bookId={bookId}
          characterId={personajePopupId}
          ultimoCapitulo={progreso?.last_read_chapter}
          onClose={() => setPersonajePopupId(null)}
        />
      )}
    </div>
  );
}
