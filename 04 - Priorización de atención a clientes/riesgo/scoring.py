"""Cálculo del Churn Risk Score por cliente a partir de las señales de senales.py."""
from dataclasses import dataclass
from datetime import date
from typing import Any

from riesgo.configuracion_riesgo import ConfiguracionRiesgo
from riesgo.senales import calcular_senales


@dataclass(frozen=True)
class ContribucionRiesgo:
    variable: str
    subpuntaje: float
    puntos: float
    datos: dict[str, Any]


@dataclass(frozen=True)
class ResultadoRiesgoCliente:
    id_cliente: str
    cliente: str
    score: float
    nivel: str
    contribuciones: list[ContribucionRiesgo]


def calcular_scores_riesgo(
    clientes: list[dict],
    usuarios_por_cliente: dict[str, list[dict]],
    tickets_por_cliente: dict[str, list[dict]],
    configuracion: ConfiguracionRiesgo,
    hoy: date,
) -> list[ResultadoRiesgoCliente]:
    resultados = []
    for cliente in clientes:
        id_cliente = cliente["ID"]
        senales = calcular_senales(
            cliente=cliente,
            filas_usuario=usuarios_por_cliente.get(id_cliente, []),
            filas_ticket=tickets_por_cliente.get(id_cliente, []),
            parametros=configuracion.parametros,
            puntajes_pago_atrasado=configuracion.puntajes_pago_atrasado,
            hoy=hoy,
        )

        contribuciones = [
            ContribucionRiesgo(
                variable=variable.nombre,
                subpuntaje=senales[variable.nombre][0],
                puntos=variable.peso * senales[variable.nombre][0],
                datos=senales[variable.nombre][1],
            )
            for variable in configuracion.variables_activas
        ]
        score = round(sum(c.puntos for c in contribuciones), 1)

        resultados.append(ResultadoRiesgoCliente(
            id_cliente=id_cliente,
            cliente=cliente["Cliente"],
            score=score,
            nivel=configuracion.clasificar(score),
            contribuciones=sorted(contribuciones, key=lambda c: c.puntos, reverse=True),
        ))
    return resultados
