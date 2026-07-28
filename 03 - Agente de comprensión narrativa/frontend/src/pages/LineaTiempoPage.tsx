import { useState } from "react";
import { useParams } from "react-router-dom";
import { LineaTiempoLanes } from "../components/LineaTiempoLanes";
import { ResumenesCapitulos } from "../components/ResumenesCapitulos";
import { useProgreso } from "../hooks/useProgreso";
import { useLineaTiempo, useResumenesCapitulo } from "../hooks/useTimeline";

export function LineaTiempoPage() {
  const { bookId = "" } = useParams<{ bookId: string }>();
  const { data: progreso } = useProgreso(bookId);
  const [orden, setOrden] = useState<"narrativo" | "historia">("narrativo");
  const { data, isLoading } = useLineaTiempo(bookId, orden, progreso?.last_read_chapter);
  const { data: resumenes, isLoading: cargandoResumenes } = useResumenesCapitulo(bookId, progreso?.last_read_chapter);

  return (
    <div className="pagina pagina-ancha">
      <h1>Línea de tiempo global</h1>
      {isLoading && <p>Cargando…</p>}
      {data && <LineaTiempoLanes data={data} orden={orden} onChangeOrden={setOrden} />}

      {cargandoResumenes && <p>Cargando resúmenes…</p>}
      {resumenes && <ResumenesCapitulos capitulos={resumenes.capitulos} />}
    </div>
  );
}
