# Chatbot de preguntas frecuentes

Chatbot de atención al cliente para un negocio ficticio (una panadería) construido con **Streamlit** y **Gemini** (`gemini-3.5-flash-lite` vía `google-genai`). Además de responder preguntas, el propio sistema **autogestiona su base de FAQ**: detecta qué se pregunta con frecuencia y va agrupando/actualizando esas preguntas sin intervención manual.

## Qué se practicó aquí

- Diseñar un **prompt de sistema** que combina instrucciones fijas de rol con conocimiento de negocio inyectado dinámicamente.
- Forzar **salida estructurada** del LLM con un esquema Pydantic en vez de parsear texto libre.
- Usar el LLM como **clasificador** (de intención) y como **generador de respuesta** en una sola llamada.
- Delegar al LLM una tarea de "mantenimiento de conocimiento" (deduplicación semántica).
- Manejar fallos del LLM sin romper la experiencia de usuario.

## Cómo se modeló la interacción con el LLM

El prompt de sistema (`gemini_client.construir_prompt_sistema`) se arma en tiempo de ejecución concatenando:

1. Instrucciones fijas de rol (quién es el asistente, qué puede y no puede hacer — por ejemplo, no toma pedidos, solo informa).
2. La lista de intenciones válidas que el modelo puede devolver.
3. Todo el contenido de `conocimiento_negocio.json` (horarios, ubicación, servicios, contacto) volcado como texto — la única "fuente de verdad" que el modelo puede citar.
4. Las últimas 2 interacciones de la conversación, como ventana corta de contexto (no hay memoria persistente entre sesiones distintas).

Con ese prompt, cada mensaje del usuario dispara **una llamada a Gemini** pidiendo `response_mime_type="application/json"` y `response_schema=RespuestaLLM`.

## Salida estructurada:

```python
class RespuestaLLM(BaseModel):
    intencion_detectada: Intencion       # Enum cerrado: consultar_horario, consultar_ubicacion,
                                          # consultar_servicio, consultar_contacto, saludo,
                                          # despedida, pregunta_desconocida, solicitar_atencion_humana
    confianza_intencion: float
    respuesta_generada: str
    fuentes_consultadas: list[str]
    requiere_atencion_humana: bool
    informacion_faltante: list[str]
```

Pedir esto en un único JSON tipado (en vez de solo el texto de la respuesta) permite que la aplicación tome decisiones de negocio sobre la respuesta del modelo: saber si la pregunta encaja en el catálogo de FAQ, si el modelo está "seguro" de su clasificación, si hace falta escalar a un humano, y qué parte del conocimiento usó para responder (trazabilidad).

## Segundo LLM: curador de FAQ

Cada vez que un mensaje se clasifica con una intención "de FAQ" (por ejemplo `consultar_horario`), se dispara una **segunda llamada al LLM**, independiente de la primera, con su propio esquema:

```python
class DecisionFaq(BaseModel):
    es_nueva: bool
    indice_coincidencia: int | None
    actualizar_respuesta: bool
```

Se le pasa el mensaje nuevo y las preguntas ya registradas bajo esa intención, y el modelo decide si es una pregunta nueva o **una variación semántica de una ya existente**. Con esa decisión, `storage.py` actualiza el contador de frecuencia y reordena el top de preguntas destacadas.

## Manejo de errores

Si la llamada al LLM falla, no se propaga la excepción a la interfaz: se devuelve una `RespuestaLLM` de emergencia (`_respuesta_fallback`) que sugiere contacto directo (WhatsApp) y marca `requiere_atencion_humana=True`. Además, cada interacción se audita guardando modelo usado, tiempo de respuesta y si hubo error, en `historial_conversaciones.json`.

## Estructura

```
app.py                        # UI Streamlit: chat, FAQ destacada, sliders de calificación
gemini_client.py               # Prompts, llamadas a Gemini, esquemas de respuesta, fallback de error
schemas.py                     # Modelos Pydantic: Intencion, RespuestaLLM, DecisionFaq
storage.py                     # Persistencia JSON: conocimiento, historial, FAQ y su deduplicación
conocimiento_negocio.json       # Base de conocimiento del negocio
preguntas_frecuentes.json       # FAQ acumulada por intención con contador de frecuencia
historial_conversaciones.json   # Historial de mensajes con auditoría (modelo, tiempo, error, satisfacción)
notas.txt                       # Notas de diseño originales
```

## Cómo correrlo

1. `pip install -r requirements.txt`
2. Definir la API key de Gemini en `.streamlit/secrets.toml`:
   ```toml
   GEMINI_API_KEY = "tu_api_key"
   ```
3. `streamlit run app.py`
