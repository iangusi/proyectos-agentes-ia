"""Cálculo del Business Priority Score por cliente."""
from dataclasses import dataclass

from priorizador.configuracion_negocio import ConfiguracionNegocio
from priorizador.normalizacion import min_max


@dataclass(frozen=True)
class Contribucion:
    variable: str
    subpuntaje: float
    puntos: float


@dataclass(frozen=True)
class ResultadoCliente:
    id_cliente: str
    cliente: str
    score: float
    clasificacion: str
    contribuciones: list[Contribucion]


def _subpuntajes_por_cliente(clientes: list[dict], configuracion: ConfiguracionNegocio) -> list[dict[str, float]]:
    contrato_norm = min_max([float(c["Valor Contrato (USD/año)"]) for c in clientes])
    licencias_norm = min_max([float(c["Licencias"]) for c in clientes])

    resultado = []
    for i, cliente in enumerate(clientes):
        resultado.append({
            "Contrato": contrato_norm[i],
            "Licencias": licencias_norm[i],
            "Segmento": configuracion.puntajes_segmento[cliente["Segmento Estratégico"]],
            "Potencial": configuracion.puntajes_potencial[cliente["Potencial Expansión"]],
            "Tamaño Empresa": configuracion.puntajes_tamano[cliente["Tamaño de la Empresa"]],
        })
    return resultado


def calcular_scores(clientes: list[dict], configuracion: ConfiguracionNegocio) -> list[ResultadoCliente]:
    subpuntajes_todos = _subpuntajes_por_cliente(clientes, configuracion)

    resultados = []
    for cliente, subpuntajes in zip(clientes, subpuntajes_todos):
        contribuciones = [
            Contribucion(
                variable=variable.nombre,
                subpuntaje=subpuntajes[variable.nombre],
                puntos=variable.peso * subpuntajes[variable.nombre],
            )
            for variable in configuracion.variables_activas
        ]
        score = round(sum(c.puntos for c in contribuciones), 1)
        resultados.append(ResultadoCliente(
            id_cliente=cliente["ID"],
            cliente=cliente["Cliente"],
            score=score,
            clasificacion=configuracion.clasificar(score),
            contribuciones=sorted(contribuciones, key=lambda c: c.puntos, reverse=True),
        ))
    return resultados
