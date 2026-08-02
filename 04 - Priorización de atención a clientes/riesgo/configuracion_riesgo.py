"""Lee las tablas de configuración del riesgo desde el Sheet (pesos, mapeos, parámetros,
umbrales de clasificación). Si alguna pestaña no existe todavía, la crea con valores por
defecto — así el módulo es ejecutable de inmediato sin armar las pestañas a mano.
"""
from dataclasses import dataclass

from riesgo.sheets_client import ClienteSheets

RISK_CONFIG_DEFAULT = [
    {"Variable": "Uso", "Peso": 0.30, "Activa": "Sí"},
    {"Variable": "Incremento Tickets", "Peso": 0.15, "Activa": "Sí"},
    {"Variable": "Tickets Sin Resolver", "Peso": 0.15, "Activa": "Sí"},
    {"Variable": "Pago Atrasado", "Peso": 0.20, "Activa": "Sí"},
    {"Variable": "Renovación Próxima", "Peso": 0.10, "Activa": "Sí"},
    {"Variable": "Sentimiento", "Peso": 0.10, "Activa": "Sí"},
]

PAGO_ATRASADO_CONFIG_DEFAULT = [
    {"Valor": "Sí", "Score": 100},
    {"Valor": "No", "Score": 0},
]

RISK_PARAMS_DEFAULT = [
    {"Parámetro": "Meses Recientes Uso", "Valor": 3},
    {"Parámetro": "Caída Máxima Uso %", "Valor": 50},
    {"Parámetro": "Ventana Incremento Tickets (días)", "Valor": 90},
    {"Parámetro": "Incremento Máximo Tickets %", "Valor": 100},
    {"Parámetro": "Máximo Tickets Sin Resolver", "Valor": 3},
    {"Parámetro": "Meses Recientes Satisfacción", "Valor": 3},
    {"Parámetro": "Caída Máxima Satisfacción", "Valor": 2.0},
    {"Parámetro": "Días Ventana Renovación Riesgo", "Valor": 90},
]

RISK_THRESHOLD_DEFAULT = [
    {"Nivel": "Bajo", "Mínimo": 0, "Máximo": 25},
    {"Nivel": "Medio", "Mínimo": 26, "Máximo": 50},
    {"Nivel": "Alto", "Mínimo": 51, "Máximo": 75},
    {"Nivel": "Crítico", "Mínimo": 76, "Máximo": 100},
]


@dataclass(frozen=True)
class VariableRiesgo:
    nombre: str
    peso: float


@dataclass(frozen=True)
class RangoRiesgo:
    nivel: str
    minimo: float
    maximo: float


@dataclass
class ConfiguracionRiesgo:
    variables_activas: list[VariableRiesgo]
    puntajes_pago_atrasado: dict[str, float]
    parametros: dict[str, float]
    rangos_riesgo: list[RangoRiesgo]

    def clasificar(self, score: float) -> str:
        candidatos = sorted(self.rangos_riesgo, key=lambda r: r.minimo)
        nivel = candidatos[0].nivel
        for rango in candidatos:
            if score < rango.minimo:
                break
            nivel = rango.nivel
        return nivel


def _leer_o_bootstrapear(cliente: ClienteSheets, nombre: str, filas_default: list[dict]) -> list[dict]:
    if not cliente.hoja_existe(nombre):
        cliente.escribir_hoja(nombre, filas_default)
        return filas_default
    filas = cliente.leer_hoja(nombre)
    return filas if filas else filas_default


def cargar_configuracion(cliente: ClienteSheets) -> ConfiguracionRiesgo:
    risk_config = _leer_o_bootstrapear(cliente, "RiskConfig", RISK_CONFIG_DEFAULT)
    pago_atrasado_config = _leer_o_bootstrapear(cliente, "PagoAtrasadoConfig", PAGO_ATRASADO_CONFIG_DEFAULT)
    params_config = _leer_o_bootstrapear(cliente, "RiskParamsConfig", RISK_PARAMS_DEFAULT)
    threshold_config = _leer_o_bootstrapear(cliente, "RiskThresholdConfig", RISK_THRESHOLD_DEFAULT)

    variables_activas_sin_normalizar = [
        VariableRiesgo(nombre=fila["Variable"], peso=float(fila["Peso"]))
        for fila in risk_config
        if str(fila["Activa"]).strip().lower() in ("sí", "si", "true", "yes")
    ]
    suma_pesos = sum(v.peso for v in variables_activas_sin_normalizar)
    variables_activas = [
        VariableRiesgo(nombre=v.nombre, peso=v.peso / suma_pesos)
        for v in variables_activas_sin_normalizar
    ]

    return ConfiguracionRiesgo(
        variables_activas=variables_activas,
        puntajes_pago_atrasado={fila["Valor"]: float(fila["Score"]) for fila in pago_atrasado_config},
        parametros={fila["Parámetro"]: float(fila["Valor"]) for fila in params_config},
        rangos_riesgo=[
            RangoRiesgo(
                nivel=fila["Nivel"],
                minimo=float(fila["Mínimo"]),
                maximo=float(fila["Máximo"]),
            )
            for fila in threshold_config
        ],
    )
