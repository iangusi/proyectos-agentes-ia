"""Lee (o bootstrapea) la tabla de umbrales de clasificación del Puntaje de Atención."""
from dataclasses import dataclass

from priorizador.sheets_client import ClienteSheets

ATENCION_THRESHOLD_DEFAULT = [
    {"Nivel": "Bajo", "Mínimo": 0, "Máximo": 25},
    {"Nivel": "Medio", "Mínimo": 26, "Máximo": 50},
    {"Nivel": "Alto", "Mínimo": 51, "Máximo": 75},
    {"Nivel": "Urgente", "Mínimo": 76, "Máximo": 100},
]


@dataclass(frozen=True)
class RangoAtencion:
    nivel: str
    minimo: float
    maximo: float


@dataclass
class ConfiguracionAtencion:
    rangos_atencion: list[RangoAtencion]

    def clasificar(self, score: float) -> str:
        candidatos = sorted(self.rangos_atencion, key=lambda r: r.minimo)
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


def cargar_configuracion(cliente: ClienteSheets) -> ConfiguracionAtencion:
    threshold_config = _leer_o_bootstrapear(cliente, "AtencionThresholdConfig", ATENCION_THRESHOLD_DEFAULT)

    return ConfiguracionAtencion(
        rangos_atencion=[
            RangoAtencion(
                nivel=fila["Nivel"],
                minimo=float(fila["Mínimo"]),
                maximo=float(fila["Máximo"]),
            )
            for fila in threshold_config
        ],
    )
