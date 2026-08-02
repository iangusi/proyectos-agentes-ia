# Priorización de atención a clientes

Sistema de scoring para atención al cliente B2B (estilo Customer Success): a partir de datos de
cada cliente (contrato, licencias, segmento, uso mensual, tickets, sentimiento, pagos y
renovación) calcula tres puntajes que se escriben como pestañas en un Google Sheet: qué tan
prioritario es el cliente para el negocio, qué tan en riesgo de abandono (churn) está, y un
puntaje final de atención que combina ambos. Es el único proyecto del curso que **no usa ningún
LLM**: toda la "inteligencia" es lógica de negocio determinista (ponderaciones configurables,
normalización, umbrales), pensada como el motor de reglas que un agente futuro podría consultar
como herramienta.

## Qué se practicó aquí

- **Google Sheets como base de datos *y* como motor de configuración**: cada módulo lee sus
  propias tablas de configuración (pesos, umbrales, scores por categoría) desde pestañas del
  Sheet y las bootstrapea con valores por defecto si no existen (`priorizador/configuracion_negocio.py`,
  `riesgo/configuracion_riesgo.py`, `combinado/configuracion_atencion.py`). Así alguien de negocio
  puede ajustar el modelo editando el Sheet, sin tocar código.
- **Pesos activables y renormalizados**: cada variable de configuración tiene un peso y un flag
  `Activa`; solo las activas participan en el cálculo y sus pesos se renormalizan para sumar 1
  (`riesgo/configuracion_riesgo.py`).
- **Separar el cálculo de la explicación**: en `priorizador/` y `riesgo/`, `scoring.py` calcula
  subpuntajes ponderados por variable o señal, y `explicabilidad.py` traduce cada contribución en
  una frase legible con su signo y puntos (p.ej. *"Uso bajó 42% respecto a su promedio habitual
  (+13)"*).
- **Combinar dos scores independientes con media geométrica** en vez de un promedio:
  `combinado/generar_atencion.py` calcula `(prioridad × riesgo) ** 0.5`, exigiendo que ambos sean
  altos para que un cliente salga como urgente.
- **Módulos autocontenidos a propósito**: `seed`, `priorizador`, `riesgo` y `combinado` no
  comparten código entre sí — incluso `sheets_client.py` está duplicado entre `priorizador/` y
  `riesgo/` — para que cada uno pueda ejecutarse o copiarse de forma aislada.
- Primer proyecto del curso sin Pydantic: usa `@dataclass(frozen=True)` para resultados
  inmutables y dataclasses simples para configuración en memoria.

## Arquitectura: pipeline secuencial sobre un Sheet compartido

```
seed/         Genera clientes, uso mensual y tickets falsos (Faker) y los siembra en el Sheet
priorizador/  Lee "Clientes" → Business Priority Score (valor de contrato, licencias, segmento,
              potencial, tamaño) → escribe pestaña "Priorizacion"
riesgo/       Lee "Clientes"/"Usuarios"/"Tikets" → Churn Risk Score (6 señales: caída de uso,
              incremento de tickets, tickets sin resolver, sentimiento, pago atrasado, renovación
              próxima) → escribe pestaña "Riesgo"
combinado/    Ejecuta priorizador y riesgo, cruza resultados por ID de cliente, calcula el
              Puntaje de Atención (media geométrica) → escribe pestaña "Atencion"
```

Google Sheets funciona como bus de datos entre módulos: cada uno lee de unas pestañas y escribe
en otra, sin llamarse directamente entre sí salvo `combinado/`, que orquesta a los otros dos
importando sus funciones.

## Cómo correrlo

Este proyecto **no tiene modo fake ni tests** — necesita una cuenta de servicio real de Google
con acceso de editor al Sheet.

1. `pip install -r seed/requirements.txt` (o el `requirements.txt` de cada módulo — son casi
   idénticos, solo `seed` añade `Faker`).
2. Crea una cuenta de servicio de Google, descarga su JSON en
   `credentials/google_service_account.json` y comparte el Google Sheet destino con su email.
3. Crea un `.env` en la raíz del proyecto con `GOOGLE_SHEETS_ID` y
   `GOOGLE_SHEETS_CREDENTIALS_PATH` (ver tabla abajo).
4. Corre los scripts en orden, siempre desde la raíz de `04 - Priorización de atención a clientes/`:

```bash
python -m seed.sembrar_sheets              # 1. Siembra Clientes/Usuarios/Tikets
python -m priorizador.calcular_prioridad   # 2. Escribe pestaña "Priorizacion"
python -m riesgo.calcular_riesgo           # 3. Escribe pestaña "Riesgo"
python -m combinado.generar_atencion       # 4. Corre 2 y 3 internamente, escribe pestaña "Atencion"
```

### Variables de entorno (`.env`)

| Variable | Uso |
|---|---|
| `GOOGLE_SHEETS_ID` | ID del Google Sheet que actúa como base de datos del proyecto |
| `GOOGLE_SHEETS_CREDENTIALS_PATH` | Ruta relativa (desde la raíz del proyecto) al JSON de la cuenta de servicio |
