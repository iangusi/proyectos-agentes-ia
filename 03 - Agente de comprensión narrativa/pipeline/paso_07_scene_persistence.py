"""Paso 7: persiste las escenas detectadas de un capítulo."""
from dataclasses import dataclass

from domain import tablas
from pipeline._texto_utils import contar_tokens
from pipeline.paso_06_scene_detection import EscenaDetectada
from storage.base_repo import RepositorioBase


@dataclass
class ResultadoPersistenciaEscenas:
    chapter_id: str
    scenes_saved: int
    escenas: list[dict]


def ejecutar(repo: RepositorioBase, chapter_id: str, escenas: list[EscenaDetectada]) -> ResultadoPersistenciaEscenas:
    filas_persistidas = []
    for escena in escenas:
        fila = repo.insertar(
            tablas.SCENES,
            "id",
            {
                "chapter_id": chapter_id,
                "sequence_number": escena.sequence_number,
                "title": escena.title,
                "content_text": escena.content_text,
                "start_offset": escena.start_offset,
                "end_offset": escena.end_offset,
                "word_count": len(escena.content_text.split()),
                "token_count": contar_tokens(escena.content_text),
                "detection_method": escena.detection_method,
                "boundary_confidence": escena.boundary_confidence,
            },
        )
        filas_persistidas.append(fila)

    return ResultadoPersistenciaEscenas(
        chapter_id=chapter_id,
        scenes_saved=len(filas_persistidas),
        escenas=filas_persistidas,
    )
