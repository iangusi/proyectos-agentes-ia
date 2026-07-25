"""Registro central de herramientas: única fuente de verdad de qué existe, su JSON Schema para
Gemini, y el despacho hacia tools_cliente/tools_admin. El prompt (llm/prompt_*.py) y el
dispatcher nunca deben divergir porque ambos leen de aquí.
"""
from typing import Any

from domain.contexto import ContextoEjecucion
from storage.base_repo import RepositorioBase
from tools import tools_admin, tools_cliente

TOOL_META_CLIENTE: dict[str, dict[str, Any]] = {
    "consultar_empresa": {
        "funcion": tools_cliente.consultar_empresa,
        "escritura": False,
        "descripcion": "Devuelve información oficial sobre la empresa (quiénes somos, ubicación, horarios).",
        "parametros_schema": {"type": "object", "properties": {}},
    },
    "buscar_productos": {
        "funcion": tools_cliente.buscar_productos,
        "escritura": False,
        "descripcion": "Busca productos del catálogo por categoría, texto libre y/o disponibilidad.",
        "parametros_schema": {
            "type": "object",
            "properties": {
                "categoria": {"type": "string", "description": "Categoría del producto, p. ej. Laptop, router."},
                "texto": {"type": "string", "description": "Texto libre a buscar en nombre o descripción."},
                "disponibilidad": {"type": "string", "enum": ["disponible", "no disponible"]},
            },
        },
    },
    "consultar_producto": {
        "funcion": tools_cliente.consultar_producto,
        "escritura": False,
        "descripcion": "Devuelve el detalle completo de un producto por su id.",
        "parametros_schema": {
            "type": "object",
            "properties": {"id_producto": {"type": "string"}},
            "required": ["id_producto"],
        },
    },
    "comparar_productos": {
        "funcion": tools_cliente.comparar_productos,
        "escritura": False,
        "descripcion": "Compara dos o más productos por id, lado a lado.",
        "parametros_schema": {
            "type": "object",
            "properties": {"ids": {"type": "array", "items": {"type": "string"}}},
            "required": ["ids"],
        },
    },
    "consultar_servicios": {
        "funcion": tools_cliente.consultar_servicios,
        "escritura": False,
        "descripcion": "Busca servicios del catálogo, opcionalmente por texto libre.",
        "parametros_schema": {"type": "object", "properties": {"texto": {"type": "string"}}},
    },
    "consultar_politicas": {
        "funcion": tools_cliente.consultar_politicas,
        "escritura": False,
        "descripcion": (
            "Consulta información oficial de políticas (garantía, devolución, cancelación, descuento, "
            "facturación, privacidad, horarios, ubicación, contacto, cotización). Sin categoría, devuelve todo."
        ),
        "parametros_schema": {"type": "object", "properties": {"categoria": {"type": "string"}}},
    },
    "consultar_entregas": {
        "funcion": tools_cliente.consultar_entregas,
        "escritura": False,
        "descripcion": (
            "Consulta la política de entregas/cobertura; si se da una dirección, además estima "
            "distancia, tiempo y costo de entrega."
        ),
        "parametros_schema": {"type": "object", "properties": {"direccion": {"type": "string"}}},
    },
    "consultar_pagos": {
        "funcion": tools_cliente.consultar_pagos,
        "escritura": False,
        "descripcion": "Devuelve la información oficial de métodos de pago aceptados.",
        "parametros_schema": {"type": "object", "properties": {}},
    },
    "crear_cotizacion": {
        "funcion": tools_cliente.crear_cotizacion,
        "escritura": True,
        "descripcion": (
            "Crea una cotización nueva en borrador para la conversación actual. Cancela cualquier "
            "cotización activa previa sin confirmar."
        ),
        "parametros_schema": {"type": "object", "properties": {}},
    },
    "consultar_cotizacion": {
        "funcion": tools_cliente.consultar_cotizacion,
        "escritura": False,
        "descripcion": "Devuelve la cotización activa de la conversación actual con su detalle y totales.",
        "parametros_schema": {"type": "object", "properties": {}},
    },
    "agregar_o_eliminar_conceptos": {
        "funcion": tools_cliente.agregar_o_eliminar_conceptos,
        "escritura": True,
        "descripcion": "Agrega, elimina o cambia la cantidad de un concepto (producto o servicio) de la cotización activa.",
        "parametros_schema": {
            "type": "object",
            "properties": {
                "accion": {"type": "string", "enum": ["agregar", "eliminar", "cambiar_cantidad"]},
                "tipo_item": {"type": "string", "enum": ["producto", "servicio"]},
                "id_item": {"type": "string"},
                "cantidad": {"type": "integer"},
                "id_detalle": {"type": "string"},
            },
            "required": ["accion"],
        },
    },
    "modificar_cotizacion": {
        "funcion": tools_cliente.modificar_cotizacion,
        "escritura": True,
        "descripcion": "Cambia el tipo de entrega de la cotización activa (en_tienda o a_direccion) y recalcula el costo de entrega.",
        "parametros_schema": {
            "type": "object",
            "properties": {
                "tipo_entrega": {"type": "string", "enum": ["en_tienda", "a_direccion"]},
                "direccion_entrega": {"type": "string"},
            },
            "required": ["tipo_entrega"],
        },
    },
    "cancelar_cotizacion": {
        "funcion": tools_cliente.cancelar_cotizacion,
        "escritura": True,
        "descripcion": (
            "Cancela la cotización activa de la conversación. Si estaba 'en confirmación' "
            "(confirmacion_solicitada), se cancela directamente y se notifica de inmediato al "
            "empresario, sin necesidad de escalar. Si ya está 'confirmada', devuelve "
            "requiere_escalamiento: true y no cancela nada."
        ),
        "parametros_schema": {"type": "object", "properties": {}},
    },
    "generar_pdf": {
        "funcion": tools_cliente.generar_pdf,
        "escritura": True,
        "descripcion": (
            "Genera el PDF de la cotización activa y se lo envía al cliente directo como documento "
            "de WhatsApp (no genera ningún link). Úsala solo cuando la cotización ya esté completa "
            "y lista para confirmarse, o si el cliente pide expresamente el PDF/archivo antes de eso."
        ),
        "parametros_schema": {"type": "object", "properties": {}},
    },
    "solicitar_confirmacion_cotizacion": {
        "funcion": tools_cliente.solicitar_confirmacion_cotizacion,
        "escritura": True,
        "descripcion": (
            "Usar cuando el cliente acepta la cotización activa. Crea un caso de confirmación, pausa "
            "al agente y notifica al empresario. No confirma la cotización por sí misma (eso lo hace un humano)."
        ),
        "parametros_schema": {"type": "object", "properties": {}},
    },
    "escalar_a_humano": {
        "funcion": tools_cliente.escalar_a_humano,
        "escritura": True,
        "descripcion": (
            "Escala la conversación a un humano (pago, reembolso, devolución, garantía, queja, "
            "descuento especial, información insuficiente, o el cliente pide una persona). Pausa al agente."
        ),
        "parametros_schema": {
            "type": "object",
            "properties": {
                "tipo": {
                    "type": "string",
                    "enum": ["confirmacion", "pago", "cancelacion", "devolucion", "reembolso", "garantia", "queja", "otro"],
                },
                "motivo": {"type": "string"},
                "resumen": {"type": "string", "description": "Resumen preparado para el empresario."},
            },
            "required": ["tipo", "motivo", "resumen"],
        },
    },
}

TOOL_META_ADMIN: dict[str, dict[str, Any]] = {
    "buscar_cliente": {
        "funcion": tools_admin.buscar_cliente,
        "escritura": False,
        "descripcion": "Busca clientes por teléfono exacto o coincidencia parcial de nombre.",
        "parametros_schema": {
            "type": "object",
            "properties": {"telefono": {"type": "string"}, "nombre": {"type": "string"}},
        },
    },
    "consultar_conversacion": {
        "funcion": tools_admin.consultar_conversacion,
        "escritura": False,
        "descripcion": "Busca conversaciones por id o por teléfono.",
        "parametros_schema": {
            "type": "object",
            "properties": {"id_conversacion": {"type": "string"}, "telefono": {"type": "string"}},
        },
    },
    "consultar_casos": {
        "funcion": tools_admin.consultar_casos,
        "escritura": False,
        "descripcion": "Lista casos y escalamientos, opcionalmente filtrados por cliente y/o estado.",
        "parametros_schema": {
            "type": "object",
            "properties": {
                "id_cliente": {"type": "string"},
                "estado": {"type": "string", "enum": ["abierto", "resuelto"]},
            },
        },
    },
    "consultar_cotizaciones_cliente": {
        "funcion": tools_admin.consultar_cotizaciones_cliente,
        "escritura": False,
        "descripcion": "Lista todas las cotizaciones (todas las versiones) de un cliente.",
        "parametros_schema": {
            "type": "object",
            "properties": {"id_cliente": {"type": "string"}},
            "required": ["id_cliente"],
        },
    },
    "modificar_cotizacion": {
        "funcion": tools_admin.modificar_cotizacion,
        "escritura": True,
        "descripcion": (
            "Edita directamente una cotización que todavía esté en borrador/enviada. Si ya está "
            "confirmada o en confirmacion_solicitada, usar crear_nueva_version_cotizacion en su lugar."
        ),
        "parametros_schema": {
            "type": "object",
            "properties": {
                "id_cotizacion": {"type": "string"},
                "cambios": {
                    "type": "object",
                    "description": "Campos a cambiar: tipo_entrega, direccion_entrega, costo_entrega, descuento, estado.",
                },
            },
            "required": ["id_cotizacion", "cambios"],
        },
    },
    "crear_nueva_version_cotizacion": {
        "funcion": tools_admin.crear_nueva_version_cotizacion,
        "escritura": True,
        "descripcion": "Crea una nueva versión (borrador) de una cotización ya confirmada, sin modificar la original.",
        "parametros_schema": {
            "type": "object",
            "properties": {
                "id_cotizacion": {"type": "string"},
                "cambios": {"type": "object", "description": "Campos a cambiar en la nueva versión."},
            },
            "required": ["id_cotizacion"],
        },
    },
    "confirmar_cotizacion": {
        "funcion": tools_admin.confirmar_cotizacion,
        "escritura": True,
        "descripcion": "Marca una cotización como confirmada tras validar el pago/pedido con el cliente.",
        "parametros_schema": {
            "type": "object", "properties": {"id_cotizacion": {"type": "string"}}, "required": ["id_cotizacion"],
        },
    },
    "marcar_caso": {
        "funcion": tools_admin.marcar_caso,
        "escritura": True,
        "descripcion": "Cambia el estado de un caso (abierto/resuelto) y opcionalmente agrega una nota.",
        "parametros_schema": {
            "type": "object",
            "properties": {
                "id_caso": {"type": "string"},
                "estado": {"type": "string", "enum": ["abierto", "resuelto"]},
                "nota": {"type": "string"},
            },
            "required": ["id_caso", "estado"],
        },
    },
    "pausar_agente": {
        "funcion": tools_admin.pausar_agente,
        "escritura": True,
        "descripcion": "Pausa al agente para una conversación específica.",
        "parametros_schema": {
            "type": "object",
            "properties": {"id_conversacion": {"type": "string"}, "motivo": {"type": "string"}},
            "required": ["id_conversacion"],
        },
    },
    "reactivar_agente": {
        "funcion": tools_admin.reactivar_agente,
        "escritura": True,
        "descripcion": (
            "Reactiva al agente para una conversación pausada. No envía ningún mensaje automático al "
            "cliente; el agente espera su próximo mensaje."
        ),
        "parametros_schema": {
            "type": "object",
            "properties": {"id_conversacion": {"type": "string"}, "nota": {"type": "string"}},
            "required": ["id_conversacion", "nota"],
        },
    },
}


def construir_tools_gemini(tool_meta: dict[str, dict[str, Any]]) -> list[dict]:
    return [
        {
            "type": "function",
            "name": nombre,
            "description": meta["descripcion"],
            "parameters": meta["parametros_schema"],
        }
        for nombre, meta in tool_meta.items()
    ]


def es_escritura(tool_meta: dict[str, dict[str, Any]], nombre: str) -> bool:
    meta = tool_meta.get(nombre)
    return bool(meta and meta["escritura"])


def dispatch(
    tool_meta: dict[str, dict[str, Any]],
    nombre: str,
    argumentos: dict,
    repo: RepositorioBase,
    contexto: ContextoEjecucion,
) -> Any:
    meta = tool_meta.get(nombre)
    if meta is None:
        return {"error": f"Herramienta desconocida o no permitida en este modo: {nombre}"}
    try:
        return meta["funcion"](repo, contexto, **(argumentos or {}))
    except Exception as e:
        return {"error": f"Error ejecutando {nombre}: {e}"}
