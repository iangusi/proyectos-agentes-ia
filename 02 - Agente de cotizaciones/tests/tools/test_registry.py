from domain.contexto import ContextoEjecucion
from tools import registry


def test_todas_las_herramientas_tienen_json_schema_valido():
    for tool_meta in (registry.TOOL_META_CLIENTE, registry.TOOL_META_ADMIN):
        for nombre, meta in tool_meta.items():
            assert callable(meta["funcion"]), nombre
            assert isinstance(meta["escritura"], bool), nombre
            assert isinstance(meta["descripcion"], str) and meta["descripcion"], nombre
            schema = meta["parametros_schema"]
            assert schema["type"] == "object", nombre
            assert "properties" in schema, nombre


def test_construir_tools_gemini_produce_forma_esperada():
    tools = registry.construir_tools_gemini(registry.TOOL_META_CLIENTE)
    nombres = {t["name"] for t in tools}
    assert "crear_cotizacion" in nombres
    for t in tools:
        assert t["type"] == "function"
        assert set(t.keys()) == {"type", "name", "description", "parameters"}


def test_es_escritura_distingue_lectura_de_escritura():
    assert registry.es_escritura(registry.TOOL_META_CLIENTE, "crear_cotizacion") is True
    assert registry.es_escritura(registry.TOOL_META_CLIENTE, "consultar_cotizacion") is False
    assert registry.es_escritura(registry.TOOL_META_ADMIN, "reactivar_agente") is True
    assert registry.es_escritura(registry.TOOL_META_ADMIN, "buscar_cliente") is False


def test_dispatch_herramienta_desconocida_devuelve_error(repo):
    contexto = ContextoEjecucion(id_conversacion="CONV-1", tipo_interlocutor="cliente", telefono="52155", id_cliente="CLI-1")
    resultado = registry.dispatch(registry.TOOL_META_CLIENTE, "no_existe", {}, repo, contexto)
    assert "error" in resultado


def test_dispatch_atrapa_excepcion_interna(monkeypatch, repo):
    def _explota(repo, contexto, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setitem(registry.TOOL_META_CLIENTE["consultar_empresa"], "funcion", _explota)
    contexto = ContextoEjecucion(id_conversacion="CONV-1", tipo_interlocutor="cliente", telefono="52155")
    resultado = registry.dispatch(registry.TOOL_META_CLIENTE, "consultar_empresa", {}, repo, contexto)
    assert "error" in resultado
    assert "boom" in resultado["error"]


def test_dispatch_ejecuta_herramienta_real_de_lectura(repo):
    contexto = ContextoEjecucion(id_conversacion="CONV-1", tipo_interlocutor="cliente", telefono="52155")
    resultado = registry.dispatch(registry.TOOL_META_CLIENTE, "buscar_productos", {"categoria": "router"}, repo, contexto)
    assert len(resultado["productos"]) == 1


def test_dispatch_ejecuta_herramienta_de_escritura_usando_contexto(repo):
    from services import clientes_service, conversaciones_service

    cliente = clientes_service.obtener_o_crear_por_telefono(repo, "5215500009999")
    conv = conversaciones_service.obtener_o_crear(repo, "5215500009999", "cliente", cliente["id_cliente"])
    contexto = ContextoEjecucion(
        id_conversacion=conv["id_conversacion"], tipo_interlocutor="cliente",
        telefono="5215500009999", id_cliente=cliente["id_cliente"],
    )
    resultado = registry.dispatch(registry.TOOL_META_CLIENTE, "crear_cotizacion", {}, repo, contexto)
    assert resultado["estado"] == "borrador"
    assert resultado["id_cliente"] == cliente["id_cliente"]
