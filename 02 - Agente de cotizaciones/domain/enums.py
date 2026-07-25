"""Vocabularios cerrados del dominio, compartidos entre prompts, tools y backend."""
from enum import Enum


class EstadoAgente(str, Enum):
    ACTIVO = "activo"
    PAUSADO = "pausado"


class TipoInterlocutor(str, Enum):
    CLIENTE = "cliente"
    ADMINISTRADOR = "administrador"


class TipoCliente(str, Enum):
    PROSPECTO = "prospecto"
    CLIENTE = "cliente"


class EstadoCotizacion(str, Enum):
    BORRADOR = "borrador"
    ENVIADA = "enviada"
    CONFIRMACION_SOLICITADA = "confirmacion_solicitada"
    CONFIRMADA = "confirmada"
    CANCELADA = "cancelada"
    EXPIRADA = "expirada"


ESTADOS_COTIZACION_ACTIVA = (EstadoCotizacion.BORRADOR.value, EstadoCotizacion.ENVIADA.value)
ESTADOS_COTIZACION_NO_MODIFICABLE = (
    EstadoCotizacion.CONFIRMACION_SOLICITADA.value,
    EstadoCotizacion.CONFIRMADA.value,
)


class TipoEntrega(str, Enum):
    EN_TIENDA = "en_tienda"
    A_DIRECCION = "a_direccion"


class TipoItem(str, Enum):
    PRODUCTO = "producto"
    SERVICIO = "servicio"


class TipoPrecio(str, Enum):
    FIJO = "fijo"
    TENTATIVO = "tentativo"


class TipoCaso(str, Enum):
    CONFIRMACION = "confirmacion"
    PAGO = "pago"
    CANCELACION = "cancelacion"
    DEVOLUCION = "devolucion"
    REEMBOLSO = "reembolso"
    GARANTIA = "garantia"
    QUEJA = "queja"
    OTRO = "otro"


class EstadoCaso(str, Enum):
    ABIERTO = "abierto"
    RESUELTO = "resuelto"


class OrigenMensaje(str, Enum):
    CLIENTE = "cliente"
    AGENTE = "agente"
    ADMINISTRADOR = "administrador"


class TipoContenido(str, Enum):
    TEXTO = "texto"
    IMAGEN = "imagen"
    DOCUMENTO = "documento"


class CategoriaInfoNegocio(str, Enum):
    EMPRESA = "empresa"
    PAGO = "pago"
    ENTREGA = "entrega"
    GARANTIA = "garantia"
    DEVOLUCION = "devolucion"
    CANCELACION = "cancelacion"
    DESCUENTO = "descuento"
    SERVICIO = "servicio"
    UBICACION = "ubicacion"
    HORARIO = "horario"
    CONTACTO = "contacto"
    COBERTURA = "cobertura"
    TRASLADO = "traslado"
    COTIZACION = "cotizacion"
    ATENCION = "atencion"
    DATOS_CLIENTE = "datos_cliente"
    FACTURACION = "facturacion"
    PRIVACIDAD = "privacidad"


class TipoEventoAuditoria(str, Enum):
    LLAMADA_LLM = "llamada_llm"
    FUNCTION_CALL = "function_call"
    RESULTADO_FUNCION = "resultado_funcion"
    CAMBIO_ESTADO = "cambio_estado"
    ERROR = "error"


class ClasificacionRecuperacion(str, Enum):
    CONTINUACION_CASO = "continuacion_caso"
    NUEVO_TEMA = "nuevo_tema"
    CONSULTA_GENERAL = "consulta_general"
    NUEVO_ESCALAMIENTO = "nuevo_escalamiento"
