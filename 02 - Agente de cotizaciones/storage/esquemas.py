"""Columnas y tipos por tabla, usados por sheets_repo.py para crear encabezados, castear valores
leídos de Google Sheets (todo llega como texto) y serializar de vuelta al escribir.

Nota: el documento de planeación no define un id propio para "Servicios" (a diferencia de
"Productos"), pero "Detalle de cotización" necesita id_item también para conceptos de tipo
servicio. Se agrega id_servicio (autogenerado, prefijo SERV-) como extensión práctica necesaria.
"""
from domain import tablas

# Orden exacto de columnas por tabla, tal como las describe la sección 2 del documento.
COLUMNAS: dict[str, list[str]] = {
    tablas.ADMINISTRADORES: ["id_administrador", "nombre", "telefono", "activo"],
    tablas.CLIENTES: [
        "id_cliente", "telefono", "nombre", "tipo", "fecha_primer_contacto", "fecha_ultimo_contacto",
    ],
    tablas.INFORMACION_NEGOCIO: [
        "id_informacion", "categoria", "titulo", "contenido", "activo", "ultima_actualizacion",
    ],
    tablas.PRODUCTOS: [
        "id_producto", "nombre", "categoria", "descripcion", "especificaciones", "precio",
        "disponibilidad", "garantia", "activo",
    ],
    tablas.SERVICIOS: ["id_servicio", "nombre", "descripcion", "precio", "tipo_precio", "activo"],
    tablas.CONVERSACIONES: [
        "id_conversacion", "tipo_interlocutor", "id_interlocutor", "telefono", "estado_agente",
        "id_caso_activo", "id_cotizacion_activa", "resumen_contexto", "previous_interaction_id",
        "fecha_ultimo_mensaje", "fecha_pausa", "fecha_reactivacion",
    ],
    tablas.CASOS: [
        "id_caso", "id_cliente", "id_conversacion", "id_cotizacion", "tipo", "motivo", "resumen",
        "estado", "fecha_escalamiento", "ultima_actualizacion", "nota_reactivacion",
    ],
    tablas.MENSAJES: [
        "id_mensaje", "id_conversacion", "origen", "contenido", "tipo_contenido", "archivo_url", "fecha_hora",
    ],
    tablas.COTIZACIONES: [
        "id_cotizacion", "id_cliente", "id_cotizacion_anterior", "estado", "fecha_creacion", "vigencia",
        "costo_prod_serv", "tipo_entrega", "direccion_entrega", "costo_entrega", "descuento", "total", "pdf_url",
    ],
    tablas.DETALLE_COTIZACION: [
        "id_detalle", "id_cotizacion", "tipo_item", "id_item", "descripcion", "cantidad",
        "precio_unitario", "tipo_precio", "subtotal",
    ],
    tablas.AUDITORIA: [
        "id_auditoria", "fecha_hora", "id_conversacion", "tipo_evento", "modelo", "herramienta",
        "entrada_min", "salida_min", "error",
    ],
}

_BOOL_COLS = {"activo"}
_INT_COLS = {"cantidad"}
_FLOAT_COLS = {"precio", "costo_prod_serv", "costo_entrega", "descuento", "total", "precio_unitario", "subtotal"}


def tipo_de_columna(columna: str) -> type:
    if columna in _BOOL_COLS:
        return bool
    if columna in _INT_COLS:
        return int
    if columna in _FLOAT_COLS:
        return float
    return str


def castear_valor(valor, tipo: type):
    """Convierte un valor leído de Sheets (siempre texto o ya-numérico) al tipo Python esperado."""
    if valor is None or valor == "":
        return None if tipo is not bool else False
    if tipo is bool:
        if isinstance(valor, bool):
            return valor
        return str(valor).strip().lower() in ("true", "verdadero", "1", "si", "sí")
    if tipo is int:
        return int(valor)
    if tipo is float:
        return float(valor)
    return str(valor)


def castear_registro(tabla: str, registro: dict) -> dict:
    columnas = COLUMNAS.get(tabla, list(registro.keys()))
    return {col: castear_valor(registro.get(col), tipo_de_columna(col)) for col in columnas}
