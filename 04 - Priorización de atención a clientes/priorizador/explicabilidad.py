"""Genera las frases de explicabilidad ('Valor de contrato muy alto (+35)') a partir
de las contribuciones calculadas por scoring.py.
"""
from priorizador.scoring import Contribucion, ResultadoCliente

_NIVELES = [
    (80, "muy alto"),
    (60, "alto"),
    (40, "medio"),
    (20, "bajo"),
]
_NIVEL_MINIMO = "muy bajo"


def _nivel(subpuntaje: float) -> str:
    for umbral, nombre in _NIVELES:
        if subpuntaje >= umbral:
            return nombre
    return _NIVEL_MINIMO


def _frase(contribucion: Contribucion, cliente: dict) -> str:
    puntos = round(contribucion.puntos)
    signo = "+" if puntos >= 0 else ""

    if contribucion.variable == "Contrato":
        texto = f"Valor de contrato {_nivel(contribucion.subpuntaje)}"
    elif contribucion.variable == "Licencias":
        texto = f"{_nivel(contribucion.subpuntaje).capitalize()} número de licencias"
    elif contribucion.variable == "Segmento":
        texto = f"Cliente {cliente['Segmento Estratégico']}"
    elif contribucion.variable == "Potencial":
        texto = f"{cliente['Potencial Expansión']} potencial de expansión"
    elif contribucion.variable == "Tamaño Empresa":
        texto = f"Empresa de tamaño {cliente['Tamaño de la Empresa']}"
    else:
        texto = contribucion.variable

    return f"{texto} ({signo}{puntos})"


def generar_factores(resultado: ResultadoCliente, cliente: dict) -> list[str]:
    return [_frase(c, cliente) for c in resultado.contribuciones]
