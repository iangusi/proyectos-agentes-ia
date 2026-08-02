# Proyectos de IA agéntica

Esta carpeta reúne proyectos personales que hice para aprender y practicar **IA agéntica**.

Van numerados en parte de **menor a mayor dificultad**, intentando siempre utilizar nuevas herramientas o conocimientos.

Todos parten de la misma base (Python + Gemini vía `google-genai` + Pydantic para salida estructurada). 00 y 01 son interfaces Streamlit para primeros pasos sencillos sobre chatbots y agentes; en 02 ya hay un backend FastAPI real hablando con WhatsApp y utilizando GoogleSheets como fuente de verdad; en 03 se suma una base vectorial y un frontend React propio. No solo cambia la arquitectura general sino también cómo está diseñado el razonamiento del agente. El 04 rompe el patrón a propósito: es el primer proyecto sin LLM, un motor de reglas de negocio que podría ser la herramienta que consulte un agente futuro.

## Proyectos

| # | Proyecto | Qué se practicó | De qué se trata |
|---|---|---|---|
| 00 | [Chatbot de preguntas frecuentes](./00%20-%20Chatbot%20de%20preguntas%20frecuentes/README.md) | Prompt engineering + salida estructurada (clasificación de intención integrada, sin herramientas ni orquestador) | Chatbot de atención al cliente que además autogestiona su propia base de FAQ |
| 01 | [Agente para controlar agenda](./01%20-%20Agente%20para%20controlar%20agenda/README.md) | Bucle orquestador tipo ReAct acotado + registro de herramientas + confirmación humana + memoria en varios niveles | Agente conversacional que crea/consulta/modifica eventos y deadlines de un equipo |
| 02 | [Agente de cotizaciones](./02%20-%20Agente%20de%20cotizaciones/README.md) | Function calling nativo (Interactions API de Gemini) + backend FastAPI real + Google Sheets como fuente de verdad + tests automatizados | Agente de WhatsApp que cotiza para una microempresa, genera PDFs y escala a un humano cuando hace falta |
| 03 | [Agente de comprensión narrativa](./03%20-%20Agente%20de%20comprensi%C3%B3n%20narrativa/README.md) | RAG híbrido (vectorial + estructurado) + pipeline de ingesta de 16 pasos + control de spoilers transversal + frontend React/Vite | Ayuda a un lector a entender un libro (línea de tiempo, personajes, chat) sin revelarle más de lo que ya ha leído |
| 04 | [Priorización de atención a clientes](./04%20-%20Priorizaci%C3%B3n%20de%20atenci%C3%B3n%20a%20clientes/README.md) | Scoring de negocio con Sheets como config editable + pesos ponderados/activables + explicabilidad + combinación por media geométrica | Motor de reglas sin LLM que prioriza qué cliente B2B atender primero, cruzando qué tan importante es con qué tan en riesgo de irse está |

Cada carpeta tiene su propio README, donde entro en el detalle técnico de cómo se modeló e implementó la parte de IA agéntica.
