# Proyectos de IA agéntica

Esta carpeta reúne proyectos personales que hice para aprender y practicar **IA agéntica**.

Los proyectos están numerados y ordenados de **menor a mayor dificultad**: cada uno introduce herramientas, patrones o conceptos nuevos sobre el anterior. La idea es que se pueda ver la progresión de aprendizaje recorriendo las carpetas en orden.

Todos comparten una base técnica similar (Python + Streamlit + Gemini vía `google-genai` + Pydantic para salida estructurada), lo que cambia entre proyecto y proyecto es el diseño del razonamiento del agente.

## Proyectos

| 00 | [Chatbot de preguntas frecuentes](./00%20-%20Chatbot%20de%20preguntas%20frecuentes/README.md) | Prompt engineering + salida estructurada (clasificación de intención integrada, sin herramientas ni orquestador) | Chatbot de atención al cliente que además autogestiona su propia base de FAQ

| 01 | [Agente para controlar agenda](./01%20-%20Agente%20para%20controlar%20agenda/README.md) | Bucle orquestador tipo ReAct acotado + registro de herramientas + confirmación humana + memoria en varios niveles | Agente conversacional que crea/consulta/modifica eventos y deadlines de un equipo



Cada carpeta de proyecto tiene su propio README con el detalle técnico de cómo se modeló e implementó la parte de IA agéntica.
