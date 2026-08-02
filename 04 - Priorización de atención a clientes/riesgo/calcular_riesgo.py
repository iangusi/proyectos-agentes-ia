"""Calcula el Churn Risk Score de cada cliente y lo escribe en la pestaña "Riesgo".

Uso (desde la raíz del proyecto "04 - Priorización de atención a clientes"):
    python -m riesgo.calcular_riesgo
"""
from datetime import date

from riesgo.configuracion_riesgo import cargar_configuracion
from riesgo.explicabilidad import generar_factores
from riesgo.scoring import ResultadoRiesgoCliente, calcular_scores_riesgo
from riesgo.senales import agrupar_por_id
from riesgo.sheets_client import ClienteSheets


def _imprimir_resumen(resultado: ResultadoRiesgoCliente, factores: list[str]) -> None:
    print(f"\n{resultado.id_cliente} — {resultado.cliente}")
    print(f"Churn Risk Score: {resultado.score:g}/100")
    print(f"Nivel de Riesgo: {resultado.nivel}")
    print("Factores que influyeron:")
    for factor in factores:
        print(f"  - {factor}")


def calcular_riesgo() -> list[dict]:
    cliente_sheets = ClienteSheets()

    print("Cargando configuración de riesgo...")
    configuracion = cargar_configuracion(cliente_sheets)

    print("Leyendo hojas Clientes, Usuarios y Tikets...")
    clientes = cliente_sheets.leer_hoja("Clientes")
    usuarios = cliente_sheets.leer_hoja("Usuarios")
    tickets = cliente_sheets.leer_hoja("Tikets")

    usuarios_por_cliente = agrupar_por_id(usuarios, "ID")
    tickets_por_cliente = agrupar_por_id(tickets, "ID Cliente")

    hoy = date.today()
    resultados = calcular_scores_riesgo(clientes, usuarios_por_cliente, tickets_por_cliente, configuracion, hoy)

    fecha_calculo = hoy.isoformat()
    filas_salida = []
    for resultado in resultados:
        factores = generar_factores(resultado)
        _imprimir_resumen(resultado, factores)
        filas_salida.append({
            "ID": resultado.id_cliente,
            "Cliente": resultado.cliente,
            "Churn Risk Score": resultado.score,
            "Nivel de Riesgo": resultado.nivel,
            "Factores": "; ".join(factores),
            "Fecha Cálculo": fecha_calculo,
        })

    print("\nEscribiendo pestaña Riesgo...")
    cliente_sheets.escribir_hoja("Riesgo", filas_salida)
    print(f"Listo: {len(filas_salida)} clientes evaluados.")
    return filas_salida


if __name__ == "__main__":
    calcular_riesgo()
