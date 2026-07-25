"""Generación de ids con prefijo (p. ej. PROD-0105), sin reutilizar huecos."""
from typing import Any

PREFIJOS: dict[str, str] = {
    "Administradores": "ADMIN",
    "Clientes": "CLI",
    "Información del negocio": "INFO",
    "Productos": "PROD",
    "Servicios": "SERV",
    "Conversaciones": "CONV",
    "Casos y escalamientos": "CASO",
    "Mensajes": "MSG",
    "Cotizaciones": "COT",
    "Detalle de cotización": "DET",
    "Auditoría del agente": "AUD",
}


def siguiente_id(registros: list[dict], campo_id: str, prefijo: str, ancho: int = 4) -> str:
    """Busca el mayor consecutivo numérico tras "PREFIJO-" entre `registros` y devuelve el siguiente."""
    maximo = 0
    for r in registros:
        valor = r.get(campo_id)
        if not isinstance(valor, str) or not valor.startswith(f"{prefijo}-"):
            continue
        sufijo = valor[len(prefijo) + 1:]
        if sufijo.isdigit():
            maximo = max(maximo, int(sufijo))
    return f"{prefijo}-{maximo + 1:0{ancho}d}"


def prefijo_de_tabla(tabla: str) -> str:
    prefijo = PREFIJOS.get(tabla)
    if prefijo is None:
        raise ValueError(f"No hay prefijo de id configurado para la tabla '{tabla}'.")
    return prefijo


def generar_id(registros: list[dict], campo_id: str, tabla: str, valor_explicito: Any = None) -> Any:
    """Respeta `valor_explicito` si viene poblado (ids fijos de semilla); si no, autogenera."""
    if valor_explicito is not None and valor_explicito != "":
        return valor_explicito
    return siguiente_id(registros, campo_id, prefijo_de_tabla(tabla))
