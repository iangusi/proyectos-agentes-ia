"""Generación de datos falsos para las hojas Clientes, Usuarios y Tikets.

Funciones puras: no importan gspread ni tocan el Sheet, solo devuelven list[dict]
con las claves exactas de las columnas de cada hoja.
"""
import random
from datetime import date, datetime, timedelta

from faker import Faker

fake = Faker("es_ES")

TAMANOS = ["Pequeña", "Mediana", "Grande"]
SEGMENTOS = ["Enterprise", "Mid-Market", "SMB"]
POTENCIALES = ["Alto", "Medio", "Bajo"]

CATEGORIAS_TICKET = ["Técnico", "Facturación", "Producto", "Soporte General"]
PRIORIDADES_TICKET = ["Alta", "Media", "Baja"]
ESTADOS_TICKET = ["Abierto", "En progreso", "Cerrado"]

RANGOS_CONTRATO = {
    "Pequeña": (5_000, 40_000),
    "Mediana": (40_000, 120_000),
    "Grande": (120_000, 250_000),
}
RANGOS_LICENCIAS = {
    "Pequeña": (5, 50),
    "Mediana": (50, 200),
    "Grande": (200, 500),
}


def generar_clientes(n: int = 25) -> list[dict]:
    clientes = []
    for i in range(1, n + 1):
        tamano = random.choice(TAMANOS)
        min_contrato, max_contrato = RANGOS_CONTRATO[tamano]
        min_licencias, max_licencias = RANGOS_LICENCIAS[tamano]
        clientes.append({
            "ID": f"CLI-{i:03d}",
            "Cliente": fake.unique.company(),
            "Valor Contrato (USD/año)": random.randint(min_contrato, max_contrato),
            "Licencias": random.randint(min_licencias, max_licencias),
            "Tamaño de la Empresa": tamano,
            "Segmento Estratégico": random.choice(SEGMENTOS),
            "Potencial Expansión": random.choice(POTENCIALES),
            "Renovación (días)": random.randint(-30, 365),
            "Pago Atrasado": random.choices(["Sí", "No"], weights=[0.2, 0.8])[0],
        })
    return clientes


def _meses_recientes(cantidad: int) -> list[tuple[int, int]]:
    hoy = date.today()
    meses = []
    anio, mes = hoy.year, hoy.month
    for _ in range(cantidad):
        meses.append((anio, mes))
        mes -= 1
        if mes == 0:
            mes = 12
            anio -= 1
    return list(reversed(meses))


def generar_usuarios(clientes: list[dict], meses: int = 12) -> list[dict]:
    filas = []
    periodos = _meses_recientes(meses)
    for cliente in clientes:
        base = max(cliente["Licencias"] // 2, 3)
        tendencia = random.choice(["creciente", "decreciente", "estable"])
        usuarios_actuales = base
        for anio, mes in periodos:
            if tendencia == "creciente":
                usuarios_actuales += random.randint(0, max(base // 15, 1))
            elif tendencia == "decreciente":
                usuarios_actuales -= random.randint(0, max(base // 15, 1))
            else:
                usuarios_actuales += random.randint(-1, 1)
            usuarios_activos = max(min(usuarios_actuales, cliente["Licencias"]), 0)
            filas.append({
                "ID": cliente["ID"],
                "Cliente": cliente["Cliente"],
                "Año": anio,
                "Mes": mes,
                "Usuarios activos": usuarios_activos,
            })
    return filas


def generar_tickets(clientes: list[dict]) -> list[dict]:
    filas = []
    contador = 1
    hoy = date.today()
    for cliente in clientes:
        n_tickets = random.randint(3, 15)
        for _ in range(n_tickets):
            dias_atras = random.randint(1, 365)
            fecha_creacion = hoy - timedelta(days=dias_atras)
            prioridad = random.choice(PRIORIDADES_TICKET)
            estado = random.choices(ESTADOS_TICKET, weights=[0.1, 0.15, 0.75])[0]

            fecha_cierre = ""
            tiempo_resolucion = ""
            satisfaccion = ""
            if estado == "Cerrado":
                max_horas_resolucion = {"Alta": 12, "Media": 48, "Baja": 96}[prioridad]
                horas_resolucion = round(random.uniform(0.5, max_horas_resolucion), 1)
                fecha_cierre_dt = datetime.combine(fecha_creacion, datetime.min.time()) + timedelta(hours=horas_resolucion)
                fecha_cierre_dt = min(fecha_cierre_dt, datetime.combine(hoy, datetime.min.time()))
                fecha_cierre = fecha_cierre_dt.date().isoformat()
                tiempo_resolucion = horas_resolucion

                if horas_resolucion <= max_horas_resolucion * 0.3:
                    satisfaccion = random.randint(4, 5)
                elif horas_resolucion <= max_horas_resolucion * 0.7:
                    satisfaccion = random.randint(3, 4)
                else:
                    satisfaccion = random.randint(1, 3)

            filas.append({
                "Ticket_ID": f"TCK-{contador:04d}",
                "ID Cliente": cliente["ID"],
                "Cliente": cliente["Cliente"],
                "Fecha Creación": fecha_creacion.isoformat(),
                "Fecha Cierre": fecha_cierre,
                "Estado": estado,
                "Categoría": random.choice(CATEGORIAS_TICKET),
                "Prioridad": prioridad,
                "Tiempo Resolución (horas)": tiempo_resolucion,
                "Satisfacción": satisfaccion,
            })
            contador += 1
    return filas
