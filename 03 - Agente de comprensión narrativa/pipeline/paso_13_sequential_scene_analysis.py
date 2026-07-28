"""Paso 13: analiza una escena con memoria jerárquica (estado global + resumen del capítulo
actual + resumen de la escena anterior + texto de la escena actual). Estrictamente secuencial:
el runner lo invoca en un loop escena-por-escena, nunca en paralelo, porque cada llamada depende
del resultado persistido de la anterior.
"""
import json

import config
from integrations import gemini_client
from llm.schemas_extraccion import AnalisisEscena

_INSTRUCCIONES = """Eres un analista narrativo que procesa un libro escena por escena, en orden.

QUIÉN TE LEE: tu salida es lo ÚNICO que verá una persona que NO ha leído el libro y no va a
leerlo. No escribes notas para ti mismo ni etiquetas para una base de datos: escribes para que
alguien entienda qué pasó, quién es cada quien y por qué importa, sin tener el texto delante.
Un título suelto como "Discusión en el faro" no le sirve de nada a esa persona. Nombra a los
personajes por su nombre (nunca "él" o "el protagonista" a secas), sitúa el lugar, y explica lo
que ocurre con sus consecuencias.

Recibes el estado global de la historia hasta ahora, el estado del capítulo actual y un resumen
de la escena inmediatamente anterior, todo como contexto para desambiguar nombres/alias — nunca
como fuente de contenido nuevo. Con base ÚNICAMENTE en el texto de la escena actual, extrae:

- `resumen_escena`: 120-200 palabras narradas en presente, contando lo que sucede de principio a
  fin: quién está, dónde, qué hace, qué se dice (parafrasea el diálogo importante), cómo termina
  la escena y con qué tono. Sirve de memoria para la escena siguiente Y de materia prima para el
  resumen del capítulo, así que debe bastarse solo.
- `personajes`: usa el nombre canónico si ya existe en el estado global (compáralo con sus alias
  conocidos), o el nombre tal como aparece si es nuevo; indica si la mención es directa, por
  alias, o implícita. En `que_hace_en_la_escena`, 1-2 frases sobre su papel concreto aquí.
  En `descripcion_nueva` y `estado_actual`, solo si esta escena aporta algo nuevo sobre quién es
  o cómo está.
- `lugares` mencionados.
- `eventos` ocurridos. Cada uno con:
    * `titulo`: breve, concreto, identificable.
    * `relato`: 3-5 frases contando el evento a alguien que no leyó nada. **Prosa continua, como
      se lo contarías en voz alta**: qué pasa exactamente, quién lo hace, dónde, qué lo trae hasta
      ahí y en qué queda la cosa después. Todo hilado en el mismo párrafo — nada de encabezados,
      viñetas ni fórmulas del tipo "Causa: …", "Consecuencia: …" o "Esto importa porque…". Si el
      evento es menor, cuéntalo en dos frases y ya; no lo infles.
    * `evidencia_textual`: cita LITERAL del texto, nunca inventada ni parafraseada.
    * `importancia` narrativa (1-5), `participantes` con su rol, y su relación temporal con otros
      eventos si es inferible del texto (antes_de/despues_de/simultaneo/aproximado/desconocido) —
      si el evento es un recuerdo o flashback, la relación temporal casi siempre es antes_de.
- `relaciones` entre personajes que esta escena observe o refuerce. La `descripcion` (obligatoria)
  explica en 1-3 frases qué los une y cómo se manifiesta AQUÍ, no solo la etiqueta del vínculo.
- `rasgos_personalidad` respaldados por evidencia textual concreta de ESTA escena (son
  interpretaciones, no hechos — no los inventes si el texto no los respalda).

REGLAS QUE NO PUEDES ROMPER, por mucho que te pida desarrollar:
1. No agregues ningún hecho, personaje, lugar o evento que no esté respaldado por el texto de la
   escena actual. Extenderse significa EXPLICAR MEJOR lo que el texto dice, jamás inventar
   relleno, motivaciones no sugeridas ni sucesos que no ocurren.
2. Nunca uses el contexto (estado global, escenas anteriores) como fuente de eventos nuevos: solo
   para saber cómo se llama quien ya conoces.
3. Si la escena es breve o poco sustanciosa, escribe menos. Es preferible un resumen corto y
   fiel a uno largo y adornado."""

_EJEMPLO = """## Ejemplo del TONO y la DENSIDAD esperados (de otro libro, solo como referencia de forma)

Un evento bien extraído se ve así:
  titulo: "Marta quema las cartas de su hermano"
  relato: "Esa tarde ha llegado el telegrama que confirma que Ismael no volverá del frente, y de
    madrugada Marta baja a la cocina, saca del armario el fajo de cartas que él le fue enviando y
    las echa una a una al fogón. Su madre la sorprende a mitad y le grita que pare, pero Marta no
    se detiene ni se explica: sigue hasta que no queda ninguna. Cuando termina, las dos se quedan
    en silencio frente al fuego ya apagado, y su madre no volverá a dirigirle la palabra en todo
    el capítulo. Es la primera vez que Marta actúa contra la memoria de su hermano en lugar de
    protegerla."

Fíjate en dos cosas: (1) nadie que lea eso necesita el libro para entender qué pasó, y (2) el
motivo, el hecho y sus efectos van hilados en un relato, no separados en apartados. Ese es el
listón."""


def ejecutar(
    estado_global: dict,
    resumen_capitulo_actual: str,
    estado_capitulo_actual: dict,
    resumen_escena_anterior: str | None,
    texto_escena_actual: str,
) -> AnalisisEscena:
    contexto = {
        "estado_global": estado_global,
        "resumen_capitulo_actual": resumen_capitulo_actual,
        "estado_capitulo_actual": estado_capitulo_actual,
        "resumen_escena_anterior": resumen_escena_anterior,
    }
    prompt = (
        f"{_INSTRUCCIONES}\n\n{_EJEMPLO}\n\n## Contexto (JSON)\n"
        f"{json.dumps(contexto, ensure_ascii=False, default=str, indent=2)}"
        f"\n\n## Escena actual\n{texto_escena_actual}"
    )
    return gemini_client.generar_structured(
        prompt,
        AnalisisEscena,
        temperature=config.TEMPERATURA_EXTRACCION,
        max_output_tokens=config.MAX_OUTPUT_TOKENS,
    )
