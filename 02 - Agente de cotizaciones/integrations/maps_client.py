"""Cliente HTTP para Google Maps Routes API (cálculo de distancia y tiempo de entrega)."""
import httpx

import config
from integrations.errores import ErrorMaps

_URL = "https://routes.googleapis.com/directions/v2:computeRoutes"
_FIELD_MASK = "routes.duration,routes.distanceMeters"
_TIMEOUT_SEGUNDOS = 10.0


def calcular_distancia_tiempo(origen: str, destino: str) -> dict:
    """Devuelve {"distancia_km": float, "duracion_min": float} por carretera entre `origen` y
    `destino`. Lanza ErrorMaps si falta la API key, hay timeout, error de red, o la API no
    devuelve una ruta válida."""
    if not config.GOOGLE_MAPS_API_KEY:
        raise ErrorMaps("No hay GOOGLE_MAPS_API_KEY configurada.")

    body = {
        "origin": {"address": origen},
        "destination": {"address": destino},
        "travelMode": "DRIVE",
    }
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": config.GOOGLE_MAPS_API_KEY,
        "X-Goog-FieldMask": _FIELD_MASK,
    }

    try:
        respuesta = httpx.post(_URL, json=body, headers=headers, timeout=_TIMEOUT_SEGUNDOS)
        respuesta.raise_for_status()
    except httpx.TimeoutException as e:
        raise ErrorMaps(f"Timeout al consultar Google Maps Routes: {e}") from e
    except httpx.HTTPStatusError as e:
        raise ErrorMaps(f"Google Maps Routes devolvió un error HTTP {e.response.status_code}: {e}") from e
    except httpx.HTTPError as e:
        raise ErrorMaps(f"Error de red al consultar Google Maps Routes: {e}") from e

    try:
        datos = respuesta.json()
        rutas = datos.get("routes") or []
        if not rutas:
            raise ErrorMaps("Google Maps Routes no devolvió ninguna ruta entre origen y destino.")
        ruta = rutas[0]
        distancia_km = ruta["distanceMeters"] / 1000.0
        duracion_seg = float(str(ruta["duration"]).rstrip("s"))
        duracion_min = duracion_seg / 60.0
    except ErrorMaps:
        raise
    except (KeyError, ValueError, TypeError) as e:
        raise ErrorMaps(f"Respuesta inesperada de Google Maps Routes: {e}") from e

    return {"distancia_km": distancia_km, "duracion_min": duracion_min}
