"""Calcula el Business Priority Score de cada cliente y lo escribe en la pestaña "Priorizacion".

Uso (desde la raíz del proyecto "04 - Priorización de atención a clientes"):
    python -m priorizador.calcular_prioridad
"""
from datetime import date

from priorizador.configuracion_negocio import cargar_configuracion
from priorizador.explicabilidad import generar_factores
from priorizador.scoring import calcular_scores
from priorizador.sheets_client import ClienteSheets


def _imprimir_resumen(resultado, cliente: dict, factores: list[str]) -> None:
    print(f"\n{resultado.id_cliente} — {resultado.cliente}")
    print(f"Business Priority Score: {resultado.score:g}/100")
    print(f"Clasificación: {resultado.clasificacion}")
    print("Factores que influyeron:")
    for factor in factores:
        print(f"  - {factor}")


def calcular_prioridad() -> list[dict]:
    cliente_sheets = ClienteSheets()

    print("Cargando configuración de negocio...")
    configuracion = cargar_configuracion(cliente_sheets)

    print("Leyendo hoja Clientes...")
    clientes = cliente_sheets.leer_hoja("Clientes")

    resultados = calcular_scores(clientes, configuracion)
    clientes_por_id = {c["ID"]: c for c in clientes}

    fecha_calculo = date.today().isoformat()
    filas_salida = []
    for resultado in resultados:
        cliente = clientes_por_id[resultado.id_cliente]
        factores = generar_factores(resultado, cliente)
        _imprimir_resumen(resultado, cliente, factores)
        filas_salida.append({
            "ID": resultado.id_cliente,
            "Cliente": resultado.cliente,
            "Business Priority Score": resultado.score,
            "Clasificación": resultado.clasificacion,
            "Factores": "; ".join(factores),
            "Fecha Cálculo": fecha_calculo,
        })

    print("\nEscribiendo pestaña Priorizacion...")
    cliente_sheets.escribir_hoja("Priorizacion", filas_salida)
    print(f"Listo: {len(filas_salida)} clientes priorizados.")
    return filas_salida


if __name__ == "__main__":
    calcular_prioridad()
