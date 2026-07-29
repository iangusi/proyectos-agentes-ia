"""Jerarquía común de excepciones para toda integración externa (habla-por-red).

El resto del backend atrapa ErrorConexionExterna (o una subclase específica) y degrada con
gracia: nunca debe dejar escapar una excepción cruda del SDK/librería subyacente.
"""


class ErrorConexionExterna(Exception):
    """Fallo de red, credenciales o de la API de un servicio externo."""


class ErrorGemini(ErrorConexionExterna):
    pass


class ErrorCuotaAgotada(ErrorGemini):
    """Se agotaron los ciclos de espera (config.MAX_CICLOS_ESPERA_CUOTA) sin que ninguna key
    recuperara cuota: se abandona para que el paso quede 'failed' y el libro sea reintentable
    manualmente, en vez de bloquear el BackgroundTask para siempre."""


class ErrorSupabase(ErrorConexionExterna):
    pass


class ErrorQdrant(ErrorConexionExterna):
    pass
