import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";

export function usePersonajes(bookId: string, ultimoCapitulo: number | undefined) {
  return useQuery({
    queryKey: ["personajes", bookId, ultimoCapitulo],
    queryFn: () => api.listarPersonajes(bookId),
    enabled: !!bookId && ultimoCapitulo !== undefined,
  });
}

export function useFichaPersonaje(bookId: string, characterId: string, ultimoCapitulo: number | undefined) {
  return useQuery({
    queryKey: ["ficha", bookId, characterId, ultimoCapitulo],
    queryFn: () => api.obtenerFicha(bookId, characterId),
    enabled: !!bookId && !!characterId && ultimoCapitulo !== undefined,
    retry: false,
  });
}

export function useCronologia(bookId: string, characterId: string, ultimoCapitulo: number | undefined) {
  return useQuery({
    queryKey: ["cronologia", bookId, characterId, ultimoCapitulo],
    queryFn: () => api.obtenerCronologia(bookId, characterId),
    enabled: !!bookId && !!characterId && ultimoCapitulo !== undefined,
  });
}
