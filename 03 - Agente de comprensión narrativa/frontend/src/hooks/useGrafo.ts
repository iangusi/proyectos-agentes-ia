import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";

export function useGrafo(bookId: string, ultimoCapitulo: number | undefined) {
  return useQuery({
    queryKey: ["grafo", bookId, ultimoCapitulo],
    queryFn: () => api.obtenerGrafo(bookId),
    enabled: !!bookId && ultimoCapitulo !== undefined,
  });
}
