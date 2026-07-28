import { useState } from "react";
import { useEnviarPregunta } from "../hooks/useChat";
import type { Cita, MensajeChat } from "../types/modelos";
import { Prosa } from "./Prosa";

interface Mensaje extends MensajeChat {
  citas?: Cita[];
  esInterpretacion?: boolean;
  puntosClave?: string[];
  contextoParaEntender?: string | null;
}

interface Props {
  bookId: string;
}

export function ChatWindow({ bookId }: Props) {
  const [pregunta, setPregunta] = useState("");
  const [mensajes, setMensajes] = useState<Mensaje[]>([]);
  const enviarPregunta = useEnviarPregunta(bookId);

  function enviar() {
    const preguntaActual = pregunta.trim();
    if (!preguntaActual) return;
    // El historial que viaja es el de ANTES de esta pregunta: la pregunta actual va en su propio
    // campo, y duplicarla haría que el agente la viera dos veces.
    const historial: MensajeChat[] = mensajes.map(({ autor, texto }) => ({ autor, texto }));
    setMensajes((prev) => [...prev, { autor: "usuario", texto: preguntaActual }]);
    setPregunta("");
    enviarPregunta.mutate(
      { pregunta: preguntaActual, historial },
      {
        onSuccess: (respuesta) => {
          setMensajes((prev) => [
            ...prev,
            {
              autor: "agente",
              texto: respuesta.respuesta,
              citas: respuesta.citas,
              esInterpretacion: respuesta.es_interpretacion,
              puntosClave: respuesta.puntos_clave,
              contextoParaEntender: respuesta.contexto_para_entender,
            },
          ]);
        },
        onError: (error) => {
          setMensajes((prev) => [...prev, { autor: "agente", texto: `No pude responder: ${(error as Error).message}` }]);
        },
      },
    );
  }

  return (
    <div className="chat-ventana">
      <div className="chat-mensajes">
        {mensajes.length === 0 && (
          <p className="vacio">Pregunta algo sobre lo que ha pasado hasta tu capítulo leído — nunca revelaré más de eso.</p>
        )}
        {mensajes.map((mensaje, indice) => (
          <div key={indice} className={`chat-mensaje chat-mensaje-${mensaje.autor}`}>
            <Prosa texto={mensaje.texto} />

            {mensaje.contextoParaEntender && (
              <div className="chat-contexto">
                <h4>Para entender esto</h4>
                <Prosa texto={mensaje.contextoParaEntender} />
              </div>
            )}

            {mensaje.puntosClave && mensaje.puntosClave.length > 0 && (
              <ul className="chat-puntos-clave">
                {mensaje.puntosClave.map((punto, j) => (
                  <li key={j}>{punto}</li>
                ))}
              </ul>
            )}

            {mensaje.esInterpretacion && <span className="chat-badge">interpretación, no un hecho confirmado</span>}
            {mensaje.citas && mensaje.citas.length > 0 && (
              <div className="chat-citas">Citas: {mensaje.citas.map((cita) => `cap. ${cita.chapter_number}`).join(", ")}</div>
            )}
          </div>
        ))}
        {enviarPregunta.isPending && (
          <div className="chat-mensaje chat-mensaje-agente chat-cargando" aria-label="Pensando…">
            <span className="chat-typing-punto" />
            <span className="chat-typing-punto" />
            <span className="chat-typing-punto" />
          </div>
        )}
      </div>
      <div className="chat-input">
        <input
          value={pregunta}
          onChange={(e) => setPregunta(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && enviar()}
          placeholder="Pregunta algo sobre el libro…"
        />
        <button onClick={enviar} disabled={enviarPregunta.isPending}>
          Enviar
        </button>
      </div>
    </div>
  );
}
