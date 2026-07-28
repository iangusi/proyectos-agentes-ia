import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/client";

export function useProgreso(bookId: string) {
  return useQuery({ queryKey: ["progreso", bookId], queryFn: () => api.obtenerProgreso(bookId), enabled: !!bookId });
}

export function useFijarProgreso(bookId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (lastReadChapter: number) => api.fijarProgreso(bookId, lastReadChapter),
    onSuccess: (data) => {
      queryClient.setQueryData(["progreso", bookId], data);
    },
  });
}
