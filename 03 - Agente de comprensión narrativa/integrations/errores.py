"""Jerarquía común de excepciones para toda integración externa (habla-por-red).

El resto del backend atrapa ErrorConexionExterna (o una subclase específica) y degrada con
gracia: nunca debe dejar escapar una excepción cruda del SDK/librería subyacente.
"""


class ErrorConexionExterna(Exception):
    """Fallo de red, credenciales o de la API de un servicio externo."""


class ErrorGemini(ErrorConexionExterna):
    pass


class ErrorSupabase(ErrorConexionExterna):
    pass


class ErrorQdrant(ErrorConexionExterna):
    pass
