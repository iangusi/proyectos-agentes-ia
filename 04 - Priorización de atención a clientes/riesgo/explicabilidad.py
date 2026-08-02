"""Genera las frases de explicabilidad del riesgo a partir de las contribuciones
calculadas por scoring.py, usando los datos crudos de cada señal.
"""
from riesgo.scoring import ContribucionRiesgo, ResultadoRiesgoCliente


def _frase_uso(datos: dict) -> str:
    if datos["caida_pct"] > 0:
        return f"Uso bajó {datos['caida_pct']:.0f}% respecto a su promedio habitual"
    return "Uso estable o en aumento respecto a su promedio habitual"


def _frase_incremento_tickets(datos: dict) -> str:
    if datos["incremento_pct"] > 0:
        return f"Incremento de {datos['incremento_pct']:.0f}% en tickets recientes respecto a su ritmo habitual"
    return "Ritmo de tickets estable respecto a su habitual"


def _frase_tickets_sin_resolver(datos: dict) -> str:
    if datos["categoria_recurrente"]:
        return f"Problema recurrente sin resolver en {datos['categoria_recurrente']} ({datos['conteo']} tickets abiertos)"
    if datos["conteo"] > 0:
        return f"{datos['conteo']} ticket(s) sin resolver"
    return "Sin tickets pendientes de resolver"


def _frase_sentimiento(datos: dict) -> str:
    if datos["reciente"] is None:
        return "Sin suficientes tickets cerrados para medir sentimiento"
    if datos["caida"] > 0:
        return f"Satisfacción cayó de {datos['baseline']:.1f} a {datos['reciente']:.1f}"
    return f"Satisfacción estable en {datos['reciente']:.1f}"


def _frase_pago_atrasado(datos: dict) -> str:
    return "Pago atrasado" if datos["valor"] == "Sí" else "Pagos al día"


def _frase_renovacion(datos: dict) -> str:
    dias = int(datos["dias"])
    if dias <= 0:
        return f"Contrato vencido hace {abs(dias)} días"
    return f"Renovación en {dias} días"


_FRASES_POR_VARIABLE = {
    "Uso": _frase_uso,
    "Incremento Tickets": _frase_incremento_tickets,
    "Tickets Sin Resolver": _frase_tickets_sin_resolver,
    "Sentimiento": _frase_sentimiento,
    "Pago Atrasado": _frase_pago_atrasado,
    "Renovación Próxima": _frase_renovacion,
}


def _frase(contribucion: ContribucionRiesgo) -> str:
    puntos = round(contribucion.puntos)
    signo = "+" if puntos >= 0 else ""
    generador = _FRASES_POR_VARIABLE.get(contribucion.variable)
    texto = generador(contribucion.datos) if generador else contribucion.variable
    return f"{texto} ({signo}{puntos})"


def generar_factores(resultado: ResultadoRiesgoCliente) -> list[str]:
    return [_frase(c) for c in resultado.contribuciones]
