# Agente de cotizaciones — TechNova Solutions

Agente de WhatsApp que atiende prospectos y clientes (información, catálogo, cotizaciones, PDFs, escalamiento) y a un administrador (gestión, pausa/reactivación), usando Gemini con function calling nativo (Interactions API), Google Sheets como fuente de verdad, WhatsApp Cloud API como interfaz (incluida la entrega de los PDFs de cotización como documento adjunto nativo) y Google Maps Routes API para el costo de entrega.

La especificación completa del sistema está en [`documentación y planeación/Agente de cotiza.txt`](documentación%20y%20planeación/Agente%20de%20cotiza.txt).

## Qué se practicó aquí

- Usar el **function calling nativo** de Gemini (Interactions API) en vez de simular un plan estructurado, como en el proyecto 01.
- Construir un **backend real con FastAPI** (el primer proyecto del curso sin Streamlit), expuesto a internet por webhook y consumido por WhatsApp Cloud API.
- Modelar **dos roles distintos** (cliente y administrador) sobre el mismo agente, cada uno con su propio prompt, sus propias herramientas y sus propias reglas de confirmación.
- Usar **Google Sheets como fuente de verdad** persistente, detrás de una interfaz de repositorio intercambiable (`FakeRepositorio` en memoria vs. `SheetsRepositorio` real) que permite desarrollar y testear sin ninguna credencial.
- Escribir la **primera suite de tests automatizados** del curso (pytest, ~128 tests, todos contra fakes/mocks).
- Diagnosticar y resolver **bugs reales de un backend concurrente** (cuelgue del webhook, condición de carrera entre mensajes simultáneos del mismo número) — problemas que no aparecen al construir sobre Streamlit de sesión única, como en 00 y 01.
- Diseñar la **degradación con gracia** de cada integración externa (Gemini, WhatsApp, Sheets, Maps) para que un fallo de red nunca deje colgado el proceso ni al cliente sin respuesta.

## Function calling nativo con la Interactions API de Gemini

A diferencia de 01 (donde el LLM devuelve un JSON con un "plan" que el backend interpreta), aquí cada llamada usa `client.interactions.create` con `tools=[...]`: Gemini decide directamente qué función invocar y con qué argumentos (`interaction.steps` con `.type == "function_call"`, `.name`, `.arguments`). La API es *stateful* del lado del servidor: cada respuesta trae un `interaction.id` que se guarda como `previous_interaction_id` en `Conversaciones`, así la siguiente llamada continúa la conversación sin tener que reenviar manualmente todo el historial.

Ese identificador se limpia explícitamente cada vez que se reactiva al agente tras una pausa (ver más abajo), para forzar que la siguiente llamada arranque una cadena nueva con un "paquete de recuperación" en vez de continuar ciegamente una conversación que quedó interrumpida por una intervención humana.

## El bucle orquestador y el gate de confirmación de administrador

El núcleo agéntico vive en `orchestrator/orchestrator.py`, con un límite de 5 llamadas consecutivas a Gemini por mensaje entrante (igual que describe la especificación): en cada vuelta, si Gemini pide una función se ejecuta y el resultado vuelve a Gemini; si Gemini responde texto final, se envía por WhatsApp y el turno termina.

La especificación es explícita en un punto que cambia el diseño del gate de confirmación: **solo aplica en modo administrador**. En modo cliente las acciones de cotización (crear, agregar/quitar conceptos, cambiar entrega) se ejecutan directo — la única confirmación del lado cliente es conversacional, vía la herramienta `solicitar_confirmacion_cotizacion`, que pausa al agente y crea un caso para el administrador. En modo administrador, en cambio, `orchestrator/confirmacion.py` intercepta cualquier acción sensible antes de ejecutarla.

## Concurrencia: un lock por conversación

WhatsApp manda un webhook por mensaje, y cada uno se procesa en un hilo distinto del thread-pool de `BackgroundTasks`. Con uvicorn en un solo proceso, dos mensajes casi simultáneos del mismo número corrían `procesar_mensaje_entrante` en paralelo sobre la misma conversación — un problema real, no hipotético, encontrado al probar el servidor con tráfico real. El único lock que ya existía (`storage/sheets_repo.py`) protege una sola llamada `insertar`/`actualizar`, no la secuencia completa "leer → decidir → escribir" de la lógica de negocio. Los riesgos concretos: filas de `Conversaciones` duplicadas, `previous_interaction_id` pisado por el hilo que escribe último (dejando huérfana la cadena del otro), totales de cotización calculados sobre una foto de detalle incompleta.

La solución (`orchestrator/bloqueo_conversacion.py`) es un lock en memoria por **teléfono** (no por `id_conversacion`, porque también cubre el primer mensaje de un número nuevo que todavía no tiene conversación creada), con `timeout` configurable (`TIMEOUT_LOCK_CONVERSACION_SEGUNDOS`, 60s por defecto): si no se logra el lock a tiempo, se atrapa el `TimeoutError` y se devuelve un mensaje de error técnico en vez de dejar el hilo bloqueado para siempre. Teléfonos distintos nunca se bloquean entre sí.

## Se eliminó Google Drive: la cuenta de servicio no tiene cuota propia

El plan original (ver los documentos en `documentación y planeación/`) usaba Google Drive para almacenar los PDFs de cotización y mandar el link por WhatsApp. Al probarlo con credenciales reales, la subida fallaba siempre con `storageQuotaExceeded`: las cuentas de servicio de Google Cloud tienen **0 bytes de cuota de almacenamiento propia** en Drive, y no es un problema de permisos que se pueda arreglar compartiendo carpetas. La solución estándar de Google (una Unidad compartida) tampoco aplicaba porque la cuenta de Google del proyecto es Gmail personal, no Google Workspace.

En vez de migrar a un flujo OAuth delegado (más complejo y fuera del alcance de este proyecto de práctica), la decisión fue **eliminar Drive del proyecto por completo**: el PDF se genera localmente (`integrations/pdf_generator.py`) y se manda como documento adjunto nativo de WhatsApp — tanto al cliente como al administrador — subiéndolo en dos pasos de la WhatsApp Cloud API (`POST /media` para obtener un `media_id`, luego `POST /messages` referenciándolo). No queda ningún link ni hosting externo de por medio, y el campo `pdf_url` de `Cotizaciones` quedó sin usar (se conserva en el esquema por compatibilidad, pero ya no se escribe).

## Resiliencia ante integraciones externas

Cada integración de red (`integrations/*_client.py`) tiene su propio timeout (Gemini 20s, Sheets 15s) y su propia excepción (`Error*`), para que un servicio externo lento o caído nunca cuelgue el proceso completo — antes de tener timeouts, un solo hilo colgado en una llamada bloqueaba uvicorn entero y el siguiente mensaje de WhatsApp quedaba sin atender indefinidamente. Por eso el webhook (`api/webhook.py`) responde `{"status": "ok"}` de inmediato y delega el procesamiento real a `BackgroundTasks`, con un `try/except` por mensaje.

Esto se verificó manualmente corriendo el servidor con un `.env` vacío/inválido: la llamada a Gemini falla con `ErrorGemini` y el orquestador devuelve un mensaje seguro al cliente en vez de crashear; si falla el envío por WhatsApp, se loguea el error pero el webhook igual responde 200 (WhatsApp reintentaría innecesariamente si respondiera con error).

## Arquitectura por capas

```
domain/         Vocabularios cerrados (enums), nombres de tablas, ContextoEjecucion (sin dependencias)
storage/        Interfaz de repositorio + FakeRepositorio (memoria) + SheetsRepositorio (real)
integrations/   Clientes de red: Gemini, WhatsApp, Maps, y generación local de PDF
services/       Reglas de negocio sobre storage/integrations (clientes, cotizaciones, casos, ...)
tools/          Adaptadores entre Gemini y services/, con el registro central de herramientas
llm/            Prompts de sistema (cliente/admin) y construcción del contexto enviado a Gemini
orchestrator/   Bucle principal del agente, el lock por conversación y el gate de confirmación de administrador
api/            FastAPI: webhook de WhatsApp (verificación GET + recepción POST)
scripts/        Siembra de datos de ejemplo en un Google Sheet real
```

El backend siempre controla permisos, cálculos, estados y confirmaciones; Gemini solo entiende, recomienda y solicita herramientas.

## Cómo correrlo

1. `pip install -r requirements.txt`
2. `cp .env.example .env` — con `REPO_BACKEND=fake` (valor por defecto) el proyecto corre sin ninguna credencial real, usando un repositorio en memoria sembrado con los JSON de `documentación y planeación/`.
3. `pytest` — no requiere ninguna credencial real (corre contra `FakeRepositorio` y mocks/fakes de cada integración externa). Cubre, entre otros: cálculo y versionado de cotizaciones, congelamiento de precios en el detalle, cancelación automática de cotizaciones activas, tarifas de entrega, el bucle de tool-calling del orquestador (cliente y administrador), el gate de confirmación de administrador, el lock por conversación, la reactivación tras pausa, y el manejo de errores de conexión de las integraciones externas.
4. `uvicorn api.main:app --reload --port 8000` — para recibir webhooks reales de WhatsApp, expón el puerto con `ngrok http 8000` (u otro túnel) y configura esa URL pública + `/webhook` como Callback URL en la app de WhatsApp Cloud API (Meta for Developers), junto con el mismo valor de `WHATSAPP_VERIFY_TOKEN`. Con `GEMINI_API_KEY` vacío el servidor sigue levantando y respondiendo al webhook: las llamadas a Gemini fallarán con `ErrorGemini`, que el orquestador atrapa devolviendo un mensaje seguro al cliente en vez de crashear.

### Variables de entorno (`.env`)

| Variable | Uso |
|---|---|
| `REPO_BACKEND` | `fake` (memoria, por defecto) o `sheets` (Google Sheets real) |
| `GEMINI_API_KEY`, `MODEL_ID` | Credenciales y modelo de la Interactions API de Gemini |
| `GOOGLE_SHEETS_ID`, `GOOGLE_SHEETS_CREDENTIALS_PATH` | Google Sheets (solo si `REPO_BACKEND=sheets`) |
| `GOOGLE_MAPS_API_KEY`, `DIRECCION_TIENDA` | Cálculo de distancia/costo de entrega |
| `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_API_VERSION` | WhatsApp Cloud API |

### Sembrar un Google Sheet real

1. Crea un Google Sheet vacío y comparte edición con el correo de tu cuenta de servicio.
2. Configura `GOOGLE_SHEETS_ID` y `GOOGLE_SHEETS_CREDENTIALS_PATH` en `.env`.
3. Ejecuta `python -m scripts.sembrar_sheets` — crea las 11 pestañas con encabezados (si no existen) e inserta los datos de ejemplo de `productos.json`, `servicios.json` e `Información del negocio.json`. Es idempotente.
