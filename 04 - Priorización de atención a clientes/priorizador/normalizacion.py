"""Normalización min-max de variables continuas a escala 0-100."""


def min_max(valores: list[float]) -> list[float]:
    if not valores:
        return []
    minimo, maximo = min(valores), max(valores)
    if minimo == maximo:
        return [100.0 for _ in valores]
    rango = maximo - minimo
    return [(v - minimo) / rango * 100 for v in valores]
