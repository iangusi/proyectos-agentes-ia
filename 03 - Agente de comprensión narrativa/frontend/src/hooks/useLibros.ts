import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";
import type { ProcessingStatus } from "../types/modelos";

const ESTADOS_TERMINALES = new Set<ProcessingStatus>(["ready", "error"]);

export function useLibros() {
  return useQuery({ queryKey: ["libros"], queryFn: api.listarLibros });
}

export function useLibro(bookId: string) {
  return useQuery({
    queryKey: ["libro", bookId],
    queryFn: () => api.obtenerLibro(bookId),
    enabled: !!bookId,
    refetchInterval: (query) => {
      const libro = query.state.data;
      return libro && ESTADOS_TERMINALES.has(libro.processing_status) ? false : 2000;
    },
  });
}

export function useProcesamiento(bookId: string, processingStatus: ProcessingStatus | undefined) {
  return useQuery({
    queryKey: ["procesamiento", bookId],
    queryFn: () => api.obtenerProcesamiento(bookId),
    enabled: !!bookId,
    refetchInterval: processingStatus && ESTADOS_TERMINALES.has(processingStatus) ? false : 2000,
  });
}

export function useSubirLibro() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (formData: FormData) => api.subirLibro(formData),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["libros"] }),
  });
}

export function useAgregarCapitulo(bookId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (formData: FormData) => api.agregarCapitulo(bookId, formData),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["libro", bookId] });
      queryClient.invalidateQueries({ queryKey: ["procesamiento", bookId] });
    },
  });
}

export function useReintentarProcesamiento(bookId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => api.reintentarProcesamiento(bookId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["libros"] });
      queryClient.invalidateQueries({ queryKey: ["libro", bookId] });
      queryClient.invalidateQueries({ queryKey: ["procesamiento", bookId] });
    },
  });
}

export function useEliminarLibro() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (bookId: string) => api.eliminarLibro(bookId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["libros"] }),
  });
}
