"""Ejecuta priorizador y riesgo, hace match de sus resultados por cliente y genera la
pestaña "Atencion" con los clientes ordenados por nivel de atención (Puntaje de Atención =
media geométrica de Business Priority Score y Churn Risk Score — exige que ambos sean
altos para dar un resultado alto).

Uso (desde la raíz del proyecto "04 - Priorización de atención a clientes"):
    python -m combinado.generar_atencion
"""
from datetime import date

from combinado.configuracion_atencion import cargar_configuracion
from priorizador.calcular_prioridad import calcular_prioridad
from priorizador.sheets_client import ClienteSheets
from riesgo.calcular_riesgo import calcular_riesgo


def _imprimir_resumen(fila: dict) -> None:
    print(f"\n{fila['ID']} — {fila['Cliente']}")
    print(f"Puntaje de Atención: {fila['Puntaje de Atención']:g}/100 ({fila['Nivel de Atención']})")
    print(f"  Prioridad: {fila['Clasificación']} ({fila['Business Priority Score']:g})")
    print(f"  Riesgo: {fila['Nivel de Riesgo']} ({fila['Churn Risk Score']:g})")


def generar_atencion() -> list[dict]:
    print("=== Ejecutando priorizador ===")
    filas_prioridad = calcular_prioridad()

    print("\n=== Ejecutando riesgo ===")
    filas_riesgo = calcular_riesgo()

    prioridad_por_id = {f["ID"]: f for f in filas_prioridad}
    riesgo_por_id = {f["ID"]: f for f in filas_riesgo}
    ids_comunes = prioridad_por_id.keys() & riesgo_por_id.keys()

    cliente_sheets = ClienteSheets()
    configuracion = cargar_configuracion(cliente_sheets)

    fecha_calculo = date.today().isoformat()
    filas_atencion = []
    for id_cliente in ids_comunes:
        p = prioridad_por_id[id_cliente]
        r = riesgo_por_id[id_cliente]
        score_prioridad = float(p["Business Priority Score"])
        score_riesgo = float(r["Churn Risk Score"])
        puntaje_atencion = round((score_prioridad * score_riesgo) ** 0.5, 1)

        filas_atencion.append({
            "ID": id_cliente,
            "Cliente": p["Cliente"],
            "Nivel de Atención": configuracion.clasificar(puntaje_atencion),
            "Puntaje de Atención": puntaje_atencion,
            "Business Priority Score": score_prioridad,
            "Clasificación": p["Clasificación"],
            "Churn Risk Score": score_riesgo,
            "Nivel de Riesgo": r["Nivel de Riesgo"],
            "Factores": (
                f"[Prioridad {p['Clasificación']} {score_prioridad:g}] {p['Factores']} | "
                f"[Riesgo {r['Nivel de Riesgo']} {score_riesgo:g}] {r['Factores']}"
            ),
            "Fecha Cálculo": fecha_calculo,
        })

    filas_atencion.sort(key=lambda f: f["Puntaje de Atención"], reverse=True)

    print("\n=== Nivel de atención combinado ===")
    for fila in filas_atencion:
        _imprimir_resumen(fila)

    print("\nEscribiendo pestaña Atencion...")
    cliente_sheets.escribir_hoja("Atencion", filas_atencion)
    print(f"Listo: {len(filas_atencion)} clientes con nivel de atención calculado.")
    return filas_atencion


if __name__ == "__main__":
    generar_atencion()
