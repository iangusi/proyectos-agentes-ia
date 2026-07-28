import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";

export function useLineaTiempo(bookId: string, orden: "narrativo" | "historia", ultimoCapitulo: number | undefined) {
  return useQuery({
    queryKey: ["linea-tiempo", bookId, ultimoCapitulo, orden],
    queryFn: () => api.obtenerLineaTiempo(bookId, orden),
    enabled: !!bookId && ultimoCapitulo !== undefined,
  });
}

export function useResumenesCapitulo(bookId: string, ultimoCapitulo: number | undefined) {
  return useQuery({
    queryKey: ["resumenes-capitulo", bookId, ultimoCapitulo],
    queryFn: () => api.obtenerResumenesCapitulo(bookId),
    enabled: !!bookId && ultimoCapitulo !== undefined,
  });
}
