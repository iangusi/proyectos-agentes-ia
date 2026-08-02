"""Calcula, por cliente, cada una de las 6 señales de riesgo a partir de Usuarios/Tikets/
Clientes. Cada señal devuelve un subpuntaje 0-100 (100 = máximo riesgo) más los datos
crudos que la explican (para explicabilidad.py).
"""
from collections import Counter
from datetime import date, timedelta
from statistics import mean
from typing import Any


def _clamp(valor: float, minimo: float = 0.0, maximo: float = 100.0) -> float:
    return max(minimo, min(maximo, valor))


def agrupar_por_id(filas: list[dict], campo_id: str) -> dict[str, list[dict]]:
    agrupado: dict[str, list[dict]] = {}
    for fila in filas:
        agrupado.setdefault(fila[campo_id], []).append(fila)
    return agrupado


def senal_uso(filas_usuario: list[dict], parametros: dict[str, float]) -> tuple[float, dict[str, Any]]:
    ordenadas = sorted(filas_usuario, key=lambda f: (int(f["Año"]), int(f["Mes"])))
    valores = [float(f["Usuarios activos"]) for f in ordenadas]
    meses_recientes = int(parametros["Meses Recientes Uso"])

    recientes = valores[-meses_recientes:] if valores else []
    baseline_valores = valores[:-meses_recientes] if len(valores) > meses_recientes else []

    reciente_prom = mean(recientes) if recientes else 0.0
    baseline_prom = mean(baseline_valores) if baseline_valores else 0.0

    if baseline_prom <= 0:
        return 0.0, {"reciente": reciente_prom, "baseline": baseline_prom, "caida_pct": 0.0}

    caida_pct = max((baseline_prom - reciente_prom) / baseline_prom * 100, 0.0)
    subpuntaje = _clamp(caida_pct / parametros["Caída Máxima Uso %"] * 100)
    return subpuntaje, {"reciente": reciente_prom, "baseline": baseline_prom, "caida_pct": caida_pct}


def senal_incremento_tickets(filas_ticket: list[dict], parametros: dict[str, float], hoy: date) -> tuple[float, dict[str, Any]]:
    ventana_dias = int(parametros["Ventana Incremento Tickets (días)"])
    limite = hoy - timedelta(days=ventana_dias)
    fechas = [date.fromisoformat(f["Fecha Creación"]) for f in filas_ticket]

    if not fechas:
        return 0.0, {"recientes": 0, "tasa_baseline": 0.0, "incremento_pct": 0.0}

    recientes = [f for f in fechas if f >= limite]
    anteriores = [f for f in fechas if f < limite]

    fecha_min = min(fechas)
    span_dias_anteriores = (limite - fecha_min).days

    if not anteriores or span_dias_anteriores <= 0:
        return 0.0, {"recientes": len(recientes), "tasa_baseline": 0.0, "incremento_pct": 0.0}

    tasa_baseline = len(anteriores) / span_dias_anteriores * ventana_dias
    if tasa_baseline <= 0:
        subpuntaje = 100.0 if recientes else 0.0
        return subpuntaje, {"recientes": len(recientes), "tasa_baseline": tasa_baseline, "incremento_pct": 100.0 if recientes else 0.0}

    incremento_pct = max((len(recientes) - tasa_baseline) / tasa_baseline * 100, 0.0)
    subpuntaje = _clamp(incremento_pct / parametros["Incremento Máximo Tickets %"] * 100)
    return subpuntaje, {"recientes": len(recientes), "tasa_baseline": tasa_baseline, "incremento_pct": incremento_pct}


def senal_tickets_sin_resolver(filas_ticket: list[dict], parametros: dict[str, float]) -> tuple[float, dict[str, Any]]:
    sin_resolver = [f for f in filas_ticket if f["Estado"] != "Cerrado"]
    conteo = len(sin_resolver)
    conteo_por_categoria = Counter(f["Categoría"] for f in sin_resolver)
    categoria_recurrente = next((cat for cat, n in conteo_por_categoria.items() if n >= 2), None)

    if categoria_recurrente:
        subpuntaje = 100.0
    else:
        subpuntaje = _clamp(conteo / parametros["Máximo Tickets Sin Resolver"] * 100)

    return subpuntaje, {"conteo": conteo, "categoria_recurrente": categoria_recurrente}


def senal_sentimiento(filas_ticket: list[dict], parametros: dict[str, float], hoy: date) -> tuple[float, dict[str, Any]]:
    cerrados = [f for f in filas_ticket if f["Estado"] == "Cerrado" and f["Fecha Cierre"] and f["Satisfacción"] != ""]
    meses_recientes = parametros["Meses Recientes Satisfacción"]
    limite = hoy - timedelta(days=int(meses_recientes * 30))

    recientes = [float(f["Satisfacción"]) for f in cerrados if date.fromisoformat(f["Fecha Cierre"]) >= limite]
    anteriores = [float(f["Satisfacción"]) for f in cerrados if date.fromisoformat(f["Fecha Cierre"]) < limite]

    if not recientes or not anteriores:
        return 0.0, {"reciente": None, "baseline": None, "caida": 0.0}

    reciente_prom = mean(recientes)
    baseline_prom = mean(anteriores)
    caida = max(baseline_prom - reciente_prom, 0.0)
    subpuntaje = _clamp(caida / parametros["Caída Máxima Satisfacción"] * 100)
    return subpuntaje, {"reciente": reciente_prom, "baseline": baseline_prom, "caida": caida}


def senal_pago_atrasado(cliente: dict, puntajes_pago_atrasado: dict[str, float]) -> tuple[float, dict[str, Any]]:
    valor = cliente["Pago Atrasado"]
    subpuntaje = puntajes_pago_atrasado.get(valor, 0.0)
    return subpuntaje, {"valor": valor}


def senal_renovacion(cliente: dict, parametros: dict[str, float]) -> tuple[float, dict[str, Any]]:
    dias = float(cliente["Renovación (días)"])
    ventana = parametros["Días Ventana Renovación Riesgo"]

    if dias <= 0:
        subpuntaje = 100.0
    elif dias >= ventana:
        subpuntaje = 0.0
    else:
        subpuntaje = (ventana - dias) / ventana * 100

    return subpuntaje, {"dias": dias}


def calcular_senales(
    cliente: dict,
    filas_usuario: list[dict],
    filas_ticket: list[dict],
    parametros: dict[str, float],
    puntajes_pago_atrasado: dict[str, float],
    hoy: date,
) -> dict[str, tuple[float, dict[str, Any]]]:
    return {
        "Uso": senal_uso(filas_usuario, parametros),
        "Incremento Tickets": senal_incremento_tickets(filas_ticket, parametros, hoy),
        "Tickets Sin Resolver": senal_tickets_sin_resolver(filas_ticket, parametros),
        "Sentimiento": senal_sentimiento(filas_ticket, parametros, hoy),
        "Pago Atrasado": senal_pago_atrasado(cliente, puntajes_pago_atrasado),
        "Renovación Próxima": senal_renovacion(cliente, parametros),
    }
