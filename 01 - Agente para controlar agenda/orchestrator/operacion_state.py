"""Estado y serialización de la entidad Operación (ver notas.txt)."""
from dataclasses import dataclass, field
from typing import Any, Optional
from uuid import uuid4

from llm.schema import RespuestaLLM


@dataclass
class Operacion:
    id_operacion: str
    id_usuario: int
    fecha: str
    plan: list
    estado_plan: str
    estado_flujo: str
    datos_recopilados: dict
    datos_faltantes: list
    accion_propuesta: Optional[dict] = None
    requiere_confirmacion: bool = False
    confirmada: bool = False
    resultados_herramientas: list = field(default_factory=list)

    @classmethod
    def nueva(cls, id_usuario: int, fecha: str) -> "Operacion":
        return cls(
            id_operacion=uuid4().hex[:12],
            id_usuario=id_usuario,
            fecha=fecha,
            plan=["desconocido"],
            estado_plan="desconocido",
            estado_flujo="iniciado",
            datos_recopilados={},
            datos_faltantes=[],
        )

    def payload_para_llm(self) -> dict[str, Any]:
        """Campos enviados al LLM: los marcados >, + y -+ en notas.txt.

        Nunca se envían requiere_confirmacion ni confirmada (campos - puros).
        """
        return {
            "id_usuario": self.id_usuario,
            "fecha": self.fecha,
            "plan": self.plan,
            "estado_plan": self.estado_plan,
            "estado_flujo": self.estado_flujo,
            "datos_recopilados": self.datos_recopilados,
            "datos_faltantes": self.datos_faltantes,
            "accion_propuesta": self.accion_propuesta,
            "resultados_herramientas": self.resultados_herramientas,
        }

    def aplicar_respuesta_llm(self, respuesta: RespuestaLLM) -> None:
        """Copia verbatim los campos que el LLM tiene permitido fijar (marcados x en notas.txt)."""
        self.plan = [v.value for v in respuesta.plan]
        self.estado_plan = respuesta.estado_plan.value
        self.estado_flujo = respuesta.estado_flujo.value
        self.datos_recopilados = respuesta.datos_recopilados.model_dump(exclude_none=True, mode="json")
        self.datos_faltantes = [v.value for v in respuesta.datos_faltantes]
        accion = respuesta.accion_propuesta
        self.accion_propuesta = {
            "tipo": accion.tipo.value,
            "nombre_funcion": accion.nombre_funcion.value if accion.nombre_funcion else None,
            "parametros": (
                accion.parametros.model_dump(exclude_none=True, mode="json") if accion.parametros else None
            ),
            "mensaje": accion.mensaje,
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "id_operacion": self.id_operacion,
            "id_usuario": self.id_usuario,
            "fecha": self.fecha,
            "plan": self.plan,
            "estado_plan": self.estado_plan,
            "estado_flujo": self.estado_flujo,
            "datos_recopilados": self.datos_recopilados,
            "datos_faltantes": self.datos_faltantes,
            "accion_propuesta": self.accion_propuesta,
            "requiere_confirmacion": self.requiere_confirmacion,
            "confirmada": self.confirmada,
            "resultados_herramientas": self.resultados_herramientas,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Operacion":
        return cls(**data)
