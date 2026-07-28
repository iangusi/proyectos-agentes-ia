"""Implementación real de VectorRepositorioBase contra Qdrant Cloud."""
from typing import Any, Optional

import config
from integrations.errores import ErrorQdrant
from storage.vector_base_repo import (
    FiltroBusquedaVectorial,
    PuntoVectorial,
    ResultadoBusquedaVectorial,
    VectorRepositorioBase,
)

_cliente: Optional[Any] = None


def _get_cliente():
    global _cliente
    if _cliente is None:
        try:
            from qdrant_client import QdrantClient

            _cliente = QdrantClient(
                url=config.QDRANT_CLUSTER_ENDPOINT,
                api_key=config.QDRANT_APY_KEY,
                timeout=config.TIMEOUT_QDRANT_SEGUNDOS,
            )
        except Exception as e:
            raise ErrorQdrant(f"No se pudo inicializar el cliente de Qdrant: {e}") from e
    return _cliente


def _filtro_libro(book_id: str):
    from qdrant_client import models

    return models.Filter(must=[models.FieldCondition(key="book_id", match=models.MatchValue(value=book_id))])


class QdrantRepositorio(VectorRepositorioBase):
    def __init__(self, cliente: Optional[Any] = None, coleccion: Optional[str] = None) -> None:
        self._cliente_inyectado = cliente
        self._coleccion = coleccion or config.QDRANT_COLLECTION_NAME

    def _cliente(self):
        return self._cliente_inyectado if self._cliente_inyectado is not None else _get_cliente()

    def upsert_chunks(self, puntos: list[PuntoVectorial]) -> None:
        try:
            from qdrant_client import models

            self._cliente().upsert(
                collection_name=self._coleccion,
                points=[
                    models.PointStruct(id=p.chunk_id, vector=p.vector, payload=p.payload)
                    for p in puntos
                ],
            )
        except ErrorQdrant:
            raise
        except Exception as e:
            raise ErrorQdrant(f"Fallo al subir puntos a Qdrant: {e}") from e

    def buscar_similares(
        self,
        embedding_consulta: list[float],
        filtros: FiltroBusquedaVectorial,
        top_k: int = 5,
    ) -> list[ResultadoBusquedaVectorial]:
        try:
            from qdrant_client import models

            condiciones = [
                models.FieldCondition(key="book_id", match=models.MatchValue(value=filtros.book_id)),
                models.FieldCondition(
                    key="chapter_number", range=models.Range(lte=filtros.chapter_number_max)
                ),
            ]
            if filtros.character_name:
                condiciones.append(
                    models.FieldCondition(
                        key="characters", match=models.MatchValue(value=filtros.character_name)
                    )
                )
            resultado = self._cliente().query_points(
                collection_name=self._coleccion,
                query=embedding_consulta,
                query_filter=models.Filter(must=condiciones),
                limit=top_k,
                with_payload=True,
            )
            return [
                ResultadoBusquedaVectorial(chunk_id=str(punto.id), score=punto.score, payload=dict(punto.payload or {}))
                for punto in resultado.points
            ]
        except ErrorQdrant:
            raise
        except Exception as e:
            raise ErrorQdrant(f"Fallo al buscar similares en Qdrant: {e}") from e

    def eliminar_por_libro(self, book_id: str) -> int:
        try:
            from qdrant_client import models

            filtro = _filtro_libro(book_id)
            conteo = self._cliente().count(collection_name=self._coleccion, count_filter=filtro, exact=True)
            self._cliente().delete(
                collection_name=self._coleccion,
                points_selector=models.FilterSelector(filter=filtro),
            )
            return conteo.count
        except ErrorQdrant:
            raise
        except Exception as e:
            raise ErrorQdrant(f"Fallo al eliminar puntos de Qdrant: {e}") from e
