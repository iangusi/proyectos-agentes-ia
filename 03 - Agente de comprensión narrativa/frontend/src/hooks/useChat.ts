import { useMutation } from "@tanstack/react-query";
import { api } from "../api/client";
import type { MensajeChat } from "../types/modelos";

/** El historial lo mantiene el componente (no hay sesión en servidor) y viaja en cada pregunta,
 * para que el agente entienda las que se apoyan en la anterior. */
export function useEnviarPregunta(bookId: string) {
  return useMutation({
    mutationFn: ({ pregunta, historial }: { pregunta: string; historial: MensajeChat[] }) =>
      api.enviarPregunta(bookId, pregunta, historial),
  });
}
