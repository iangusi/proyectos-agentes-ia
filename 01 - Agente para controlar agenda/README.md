# Agente para controlar agenda

Agente conversacional (Streamlit + Gemini `gemini-3.5-flash-lite` vía `google-genai`) que permite a los miembros de un equipo **consultar, crear, modificar y eliminar** eventos y deadlines compartidos usando lenguaje natural.

## Qué se practicó aquí

- Modelar la salida del LLM como un **plan estructurado** (no como una sola respuesta ni como function-calling nativo).
- Construir un **bucle agéntico tipo ReAct** con límite de iteraciones, que alterna entre pensar, ejecutar herramientas y observar resultados.
- Mantener un **registro central de herramientas** como única fuente de verdad entre lo que el prompt le ofrece al modelo y lo que el backend realmente puede ejecutar.
- Insertar un **punto de control humano** antes de cualquier acción irreversible (crear/modificar/eliminar).
- Diseñar **memoria en varios niveles** con propósitos distintos (contexto conversacional, estado de tarea en curso, auditoría permanente).
- Separar el sistema en capas (`domain`, `services`, `storage`, `tools`, `llm`, `orchestrator`) para que cada una tenga una única responsabilidad.

## Salida estructurada como "plan", no function-calling nativo

En vez de usar el mecanismo de `tools=[...]` del SDK de Gemini, cada llamada al modelo pide un JSON con este esquema fijo (`llm/schema.py`):

```python
class RespuestaLLM(BaseModel):
    plan: List[Intencion]                  # secuencia de intenciones que el modelo cree necesarias
    estado_plan: Intencion                 # en cuál va actualmente
    estado_flujo: EstadoFlujoLLM           # p.ej. recopilando_datos, listo_para_ejecutar, resuelto, error
    datos_recopilados: DatosOperacion      # superconjunto plano de campos (título, fecha, usuarios, ...)
    datos_faltantes: List[CampoDato]       # qué le falta preguntar al usuario
    accion_propuesta: AccionPropuesta      # tipo="llamar_funcion" | "mandar_mensaje" + nombre_funcion + parametros
```

`DatosOperacion` es deliberadamente un **superconjunto plano** de todos los campos posibles de cualquier herramienta, en lugar de un `dict` libre: la salida estructurada de Gemini no soporta `additionalProperties`, así que aplanar el esquema es lo que permite que el mismo contrato sirva para eventos, deadlines, consultas y escrituras por igual.

Este enfoque le da al agente algo que el function-calling nativo no expone directamente: un **plan declarado y su estado**, visibles y persistibles entre iteraciones.

## El bucle orquestador (ReAct acotado)

El núcleo agéntico vive en `orchestrator/orchestrator.py::manejar_mensaje`, con un límite de `MAX_LLM_ITERACIONES = 6` (`config.py`). En cada vuelta:

1. Se llama a Gemini con el prompt de rol, el estado de la operación (`payload_para_llm()`) y el historial. El mensaje del usuario solo se envía en la primera iteración; en las siguientes, el modelo "continúa razonando" a partir de los resultados de herramientas ya acumulados — el patrón clásico *Thought → Action → Observation*.
2. Se aplica la respuesta al estado de la operación.
3. Según `accion_propuesta.tipo`:
   - **`mandar_mensaje`** → se responde al usuario y termina el turno.
   - **`llamar_funcion` de lectura** → se ejecuta de inmediato, el resultado se agrega a `resultados_herramientas`, y el bucle **continúa** (esto permite encadenar, por ejemplo, `consultar_equipos` → `crear_evento` sin que el usuario tenga que intervenir).
   - **`llamar_funcion` de escritura** → no se ejecuta todavía: se arma un mensaje de confirmación y el bucle se detiene a esperar al usuario.
4. Si se agotan las iteraciones sin resolución, se marca `estado_flujo = "error"`.

## Registro central de herramientas

`tools/registry.py` define `TOOL_META`: un diccionario con las 12 herramientas del agente (5 de consulta, 7 de escritura), donde cada entrada trae la función Python real, si es de escritura, y la descripción/parámetros en texto que se inyecta en el prompt (`llm/prompt.py::build_funciones()`). El mismo diccionario alimenta:

- el catálogo que el LLM "ve" en el prompt de sistema, y
- el `dispatch()` que ejecuta la llamada real.

Al ser una única fuente de verdad, el texto que describe una herramienta al modelo nunca puede desincronizarse de lo que esa herramienta realmente hace o acepta como parámetros.

## Confirmación humana antes de escribir

Cualquier herramienta marcada `escritura: True` pasa por `orchestrator/confirmacion.py` antes de ejecutarse: se genera un mensaje legible ("¿Confirmar la siguiente operación? Crear el evento 'X'...") y el flujo se detiene. La siguiente respuesta del usuario se evalúa con un clasificador simple basado en reglas (`es_afirmativo`, normaliza acentos/mayúsculas contra un set de palabras afirmativas) — deliberadamente **sin** usar el LLM para esta decisión, para que confirmar/cancelar sea determinista. Si el usuario confirma, se ejecuta la herramienta; si no, se le devuelve el control al LLM con `{"no_confirmada": ...}` para que reinterprete (cancele, corrija datos, o pregunte de nuevo).

## Memoria en tres niveles

| Historial público | `historial_publico.json` | Últimos `HISTORIAL_PUBLICO_MAX_MENSAJES` (12) mensajes de la conversación, mostrados en la UI | Se envía como contexto conversacional

| Operación activa | `operaciones_activas.json` | Scratchpad estructurado de la tarea en curso por usuario: plan, datos recopilados, datos faltantes, acción propuesta | Se envía filtrado: se excluyen campos de control interno como `requiere_confirmacion`/`confirmada`) 

| Historial completo | `historial_completo.json` | Log de auditoría permanente: cada llamada al LLM, ejecución de herramienta, confirmación y error | Nunca se envía al modelo

Si una operación activa quedó abierta de un día anterior, se archiva automáticamente como abandonada al iniciar una nueva — Solo existe una operación activa por usuario y por día.

## Separación de capas

```
domain/      # Enums compartidos (Intencion, EstadoFlujoLLM, TipoAccion, CampoDato, ...): vocabulario cerrado
             # usado tanto por el prompt como por el schema Pydantic y el backend
storage/     # CRUD genérico sobre archivos JSON, con locks por archivo y escritura atómica; no sabe nada de negocio
services/    # Reglas de negocio sobre storage: usuarios, equipos, deadlines, eventos (incluye detección de traslapes)
tools/       # Adaptador entre el LLM y los services: funciones planas de consulta/escritura + el registro central
llm/         # Contrato de salida (schema.py), construcción del prompt (prompt.py), wrapper del SDK (gemini_client.py)
orchestrator/ # El bucle agéntico, el estado de operación, su persistencia/auditoría y el gate de confirmación
```

### Flujo de datos de un turno

```
Usuario (chat) → orchestrator.manejar_mensaje
  → gemini_client.generar_respuesta(rol, contexto de operación, historial, mensaje) → RespuestaLLM
  → aplicar_respuesta_llm
  → si "llamar_funcion" de lectura: tools_registry.dispatch → services → storage → vuelve al LLM (repite)
  → si "llamar_funcion" de escritura: confirmacion.construir_mensaje_confirmacion → espera al usuario
  → si "mandar_mensaje": responde y termina el turno
  → cada paso se audita en historial_completo.json
```

## Cómo correrlo

1. `pip install -r requirements.txt`
2. Copiar `.env.example` a `.env` y definir `GEMINI_API_KEY`.
3. `streamlit run streamlit_app.py`
