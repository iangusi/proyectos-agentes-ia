"""Cálculo del costo de entrega por distancia, usando Google Maps Routes con degradación
a error controlado (nunca una excepción sin atrapar) cuando la API falla o no hay credenciales.
"""
from typing import Optional

import config
from integrations import maps_client
from integrations.errores import ErrorMaps
from services import auditoria_service
from storage.base_repo import RepositorioBase


def calcular_costo_entrega(repo: RepositorioBase, id_conversacion: Optional[str], direccion_destino: str) -> dict:
    try:
        distancia = maps_client.calcular_distancia_tiempo(config.DIRECCION_TIENDA, direccion_destino)
    except ErrorMaps as e:
        auditoria_service.registrar(repo, id_conversacion, "error", herramienta="entrega_service", error=str(e))
        return {
            "error": "No se pudo calcular la distancia de entrega en este momento.",
            "requiere_escalamiento": True,
        }

    km = distancia["distancia_km"]
    if km > config.DISTANCIA_MAX_KM_SIN_ESCALAMIENTO:
        return {
            "distancia_km": km,
            "duracion_min": distancia["duracion_min"],
            "requiere_escalamiento": True,
            "mensaje": "La distancia supera el límite de cobertura habitual; requiere confirmación humana.",
        }

    costo = next(c for maximo, c in config.TARIFAS_ENTREGA if km <= maximo)
    return {
        "distancia_km": km,
        "duracion_min": distancia["duracion_min"],
        "costo_entrega": costo,
        "requiere_escalamiento": False,
    }
