"""Lee las tablas de configuración del negocio desde el Sheet (pesos, puntajes por
categoría, umbrales de clasificación). Si alguna pestaña no existe todavía, la crea
con valores por defecto — así el priorizador es ejecutable de inmediato sin tener
que armar las pestañas a mano.
"""
from dataclasses import dataclass

from priorizador.sheets_client import ClienteSheets

PRIORITY_CONFIG_DEFAULT = [
    {"Variable": "Contrato", "Peso": 0.35, "Activa": "Sí"},
    {"Variable": "Licencias", "Peso": 0.20, "Activa": "Sí"},
    {"Variable": "Segmento", "Peso": 0.20, "Activa": "Sí"},
    {"Variable": "Potencial", "Peso": 0.15, "Activa": "Sí"},
    {"Variable": "Tamaño Empresa", "Peso": 0.10, "Activa": "Sí"},
]

SEGMENT_CONFIG_DEFAULT = [
    {"Segmento": "SMB", "Score": 20},
    {"Segmento": "Mid-Market", "Score": 60},
    {"Segmento": "Enterprise", "Score": 100},
]

TAMANO_CONFIG_DEFAULT = [
    {"Tamaño": "Pequeña", "Score": 20},
    {"Tamaño": "Mediana", "Score": 60},
    {"Tamaño": "Grande", "Score": 100},
]

POTENCIAL_CONFIG_DEFAULT = [
    {"Potencial": "Bajo", "Score": 20},
    {"Potencial": "Medio", "Score": 60},
    {"Potencial": "Alto", "Score": 100},
]

THRESHOLD_CONFIG_DEFAULT = [
    {"Clasificación": "Baja", "Mínimo": 0, "Máximo": 30},
    {"Clasificación": "Media", "Mínimo": 31, "Máximo": 60},
    {"Clasificación": "Alta", "Mínimo": 61, "Máximo": 80},
    {"Clasificación": "Estratégica", "Mínimo": 81, "Máximo": 100},
]


@dataclass(frozen=True)
class VariablePrioridad:
    nombre: str
    peso: float


@dataclass(frozen=True)
class RangoClasificacion:
    clasificacion: str
    minimo: float
    maximo: float


@dataclass
class ConfiguracionNegocio:
    variables_activas: list[VariablePrioridad]
    puntajes_segmento: dict[str, float]
    puntajes_tamano: dict[str, float]
    puntajes_potencial: dict[str, float]
    rangos_clasificacion: list[RangoClasificacion]

    def clasificar(self, score: float) -> str:
        candidatos = sorted(self.rangos_clasificacion, key=lambda r: r.minimo)
        clasificacion = candidatos[0].clasificacion
        for rango in candidatos:
            if score < rango.minimo:
                break
            clasificacion = rango.clasificacion
        return clasificacion


def _leer_o_bootstrapear(cliente: ClienteSheets, nombre: str, filas_default: list[dict]) -> list[dict]:
    if not cliente.hoja_existe(nombre):
        cliente.escribir_hoja(nombre, filas_default)
        return filas_default
    filas = cliente.leer_hoja(nombre)
    return filas if filas else filas_default


def cargar_configuracion(cliente: ClienteSheets) -> ConfiguracionNegocio:
    priority_config = _leer_o_bootstrapear(cliente, "PriorityConfig", PRIORITY_CONFIG_DEFAULT)
    segment_config = _leer_o_bootstrapear(cliente, "SegmentConfig", SEGMENT_CONFIG_DEFAULT)
    tamano_config = _leer_o_bootstrapear(cliente, "TamanoConfig", TAMANO_CONFIG_DEFAULT)
    potencial_config = _leer_o_bootstrapear(cliente, "PotencialConfig", POTENCIAL_CONFIG_DEFAULT)
    threshold_config = _leer_o_bootstrapear(cliente, "ThresholdConfig", THRESHOLD_CONFIG_DEFAULT)

    variables_activas_sin_normalizar = [
        VariablePrioridad(nombre=fila["Variable"], peso=float(fila["Peso"]))
        for fila in priority_config
        if str(fila["Activa"]).strip().lower() in ("sí", "si", "true", "yes")
    ]
    suma_pesos = sum(v.peso for v in variables_activas_sin_normalizar)
    variables_activas = [
        VariablePrioridad(nombre=v.nombre, peso=v.peso / suma_pesos)
        for v in variables_activas_sin_normalizar
    ]

    return ConfiguracionNegocio(
        variables_activas=variables_activas,
        puntajes_segmento={fila["Segmento"]: float(fila["Score"]) for fila in segment_config},
        puntajes_tamano={fila["Tamaño"]: float(fila["Score"]) for fila in tamano_config},
        puntajes_potencial={fila["Potencial"]: float(fila["Score"]) for fila in potencial_config},
        rangos_clasificacion=[
            RangoClasificacion(
                clasificacion=fila["Clasificación"],
                minimo=float(fila["Mínimo"]),
                maximo=float(fila["Máximo"]),
            )
            for fila in threshold_config
        ],
    )
