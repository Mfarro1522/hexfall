# Investigación: programas que manejan el PC

Notas del 26 de diciembre de 2026 para decidir por dónde sigue Hexfall: cómo trabajan Skydive y sus alternativas abiertas,
qué modelos sirven y qué falta. Este campo cambia cada semana; abre el enlace antes de fiarte de un dato.

Donde pone «probado», lo hicimos aquí. Lo demás está leído en el código o en la web de cada empresa.

## En resumen

- **Skydive gana en velocidad, no en acierto.** Ve el escritorio en vídeo y no espera entre una captura y la siguiente.
- **Ya hay un modelo abierto entrenado para esto:** DeepSeek V4.1 Flash 1214, el que Hexfall usa de fábrica.
- **Lo primero que conviene probar es darle al modelo la lista de controles de Windows,** como hacen Benson y DeepSeek
  Harness. Freefall ya la entiende, pero Hexfall no se la pasa.
- **La privacidad depende de quién ejecuta el modelo.** Como es abierto, hay empresas que lo ofrecen sin guardar nada.
- **Para usar Hexfall sin manos falta lo principal:** dar otra orden, confirmar y parar con la voz.

No hay nada decidido sobre cambiar de motor. Falta la prueba real entre Hexfall y Benson.

## Cómo trabaja cada uno

Todos repiten el mismo ciclo: mirar, decidir, actuar y comprobar. Los cuatro manejan el PC desde fuera, con el ratón, el
teclado y las funciones de accesibilidad del sistema.

| | Skydive | Hexfall (Freefall) | Benson 1.1.1 | DeepSeek Harness |
|---|---|---|---|---|
| Qué ve el modelo | Vídeo en directo de todo el escritorio | Una captura de toda la pantalla por paso | Captura y lista de controles | Captura y lista de controles de una sola ventana |
| Cómo pulsa | Con su propio cursor | Por coordenadas; si puede, sin mover tu ratón | Por el nombre o el número del control | Por el número del control; si puede, en segundo plano |
| Qué recuerda | No lo explica | Nada: en cada paso se le cuenta lo hecho | La conversación y su plan | La conversación y las ventanas elegidas |
| Modelos | Solo OpenAI | Los de Pi Agent que vean imágenes | Claude, OpenAI, OpenRouter o compatibles | Pensado para DeepSeek; otros programas lo usan por MCP |
| Funciona en | macOS 26 o posterior, Windows 10 y 11 | Windows 10 y 11 | macOS, Windows y Linux | macOS 14 o posterior, Windows 11 |
| Licencia | Cerrado, en planes de pago | MIT | MIT | MIT |

### Skydive

[OpenAI explica](https://openai.com/index/meet-skydive/) por qué va tan rápido. Antes el modelo pedía una captura, actuaba y
pedía otra. Ahora recibe vídeo de todo el escritorio, también mientras actúa, y la voz le llega como audio, sin transcribir.

- En OSWorld 2.1, una prueba de tareas de escritorio, tarda unos 2 minutos por tarea en vez de 11, con el mismo modelo y un
  acierto parecido.
- Escribe y dibuja encima de la pantalla, por ejemplo para señalarte dónde pulsar.
- Se para con un botón o con Esc dos veces, y mover el ratón te devuelve el control. Pregunta antes de enviar un mensaje o
  borrar algo para siempre.
- Va incluido en ChatGPT Business Premium y en Pro, este último salvo en el Espacio Económico Europeo, Reino Unido y Suiza.
  Hasta el 2 de enero de 2027, Plus lo puede
  [probar gratis](https://help.openai.com/en/articles/20001745-using-skydive-on-mac-and-windows) 60 minutos por semana, con
  el mismo límite de países.

### Benson

Leído en el código de la [versión 1.1.1](https://github.com/kenveroworks/benson).

- Contesta con un plan y varias acciones seguidas, y dice si le queda algo por hacer.
- No se cree su propio «terminado». `DoneGate` mira si el último paso dejó una pregunta o un botón pendiente. `EndCheck` vuelve
  a preguntar enseñando solo la orden, los pasos y la pantalla. Según sus autores, de 45 tareas que acabaron mal, la
  conversación que las hizo reconoció 9; la segunda mirada encontró un fallo en más de la mitad.
- Tras llamarlo sigue escuchando hasta que pasan cinco minutos sin usarlo. Entiende «para», «sí» y «no» en español, pero la
  palabra para despertarlo es en inglés: «Benson» o «Hey Benson».
- Tapa en las capturas los gestores de contraseñas, Signal y el navegador mientras enseña la web de un banco. Se pueden
  añadir otras apps y webs.
- Está ajustado para Claude Haiku 5.5, que es de pago por uso. Avisa de que otros modelos fallan más clics y llama experimental
  a la conexión con uno propio, que es la que necesita el plan de MiniMax.

Probado solo en seco, sin tocar el escritorio. El DeepSeek del plan de MiniMax entiende las peticiones de Benson: con una
captura inventada eligió bien el siguiente paso las 12 veces. El programa arranca y acaba una orden con un modelo simulado. Aún
no ha hecho ninguna de verdad. `Benson.exe --run "orden" --json` la hace sin interfaz, útil para compararlo.

### DeepSeek Harness

Es el programa de la propia DeepSeek, con el [código abierto](https://github.com/deepseek-ai/deepseek-harness) y una
[guía para manejar el PC](https://api-docs.deepseek.com/guides/computer_use). No lo hemos probado.

- Trabaja por apps: pide permiso para cada una y solo captura la ventana elegida. El resto de la pantalla no se envía.
- El modelo no manda acciones sueltas. Escribe un pequeño programa que las encadena, y así hace varias en cada respuesta.
- Pulsa en segundo plano en apps como los navegadores basados en Chromium. En Windows, escribir, pegar y desplazarse sí usan tu
  teclado y tu ratón, y espera a que hagas una pausa.
- Otros programas pueden usar sus manos por MCP, con `dsh --profile cua-mcp`. En teoría Hexfall también.

### Lo que Freefall trae y no usamos

Con solo la imagen, el modelo tiene que acertar las coordenadas. Con la lista recibe cada botón y cada campo con un número y
su nombre, y contesta con el número. Eso puede evitar fallos que ya tuvimos, como dar seis veces a «Me gusta» creyendo que
abría los comentarios.

`nucleo/freefall/elements.py` define esa lista, y las órdenes `press #12`, `type #7 "texto"` y `focus #3` la usan. Pero solo
llega desde el cliente nativo de Freefall. Hexfall arranca `freefall run`, que no la pasa, y en nuestros registros no hay
ninguna orden así.

`foco.py` ya lee controles con UI Automation. Se podría rellenar la lista desde fuera, como el resto de lo propio, sin tocar
`nucleo/`. Es una idea sin probar. Los juegos y las apps que dibujan su propia interfaz seguirían necesitando la imagen.

## Modelos abiertos

«Abierto» quiere decir que cualquiera puede descargarlo y ofrecerlo, no que quepa en casa. DeepSeek ocupa 510 GB.

| Modelo | Licencia | Parámetros | Para manejar el PC |
|---|---|---|---|
| [DeepSeek V4.1 Flash 1214](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214) | MIT | 552.000 millones, más [196.000 de memoria aparte](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash) | Es la primera versión que DeepSeek entrenó para ello |
| [GLM‑5.3‑Flash](https://huggingface.co/zai-org/GLM-5.3-Flash) | MIT | 320.000 millones | Ve imágenes; su ficha no habla de manejar el PC |

El `DeepSeek-Flash` del plan de MiniMax aparece en el catálogo de Pi Agent como «DeepSeek V4.1 Flash 1214». MiniMax solo dice
«DeepSeek V4.1 Flash».

DeepSeek publica estos resultados en OSWorld V2.1, medidos en las mismas 82 tareas sin internet:

| Modelo | Puntos |
|---|---|
| Claude Opus 5.5 | 87,2 |
| DeepSeek V4.1 Flash 1214 | 83,3 |
| GPT‑6.2 Sol | 75,5 |
| DeepSeek V4.1 Flash 1017, la versión anterior | 74,9 |

Son sus números, no los nuestros. Lo que medimos con órdenes reales está en el [README](../README.md#qué-modelo-elegir).

## Qué hacen con lo que reciben

Importa mucho, porque Hexfall envía capturas de **toda la pantalla**.

| Servicio | Qué dicen sus condiciones |
|---|---|
| Plan de MiniMax | El [contrato de los planes](https://platform.minimax.io/protocol/paid-agreement) remite a las [condiciones generales](https://platform.minimax.io/protocol/terms-of-service): pueden usar lo que envías y lo que responde para mejorar sus servicios. No hemos encontrado cómo desactivarlo |
| Plan de GLM (Z.ai) | [No entrena](https://docs.z.ai/legal-agreement/privacy-policy) con lo que pasa por su API, salvo por abusos o seguridad. No aclara si eso incluye el plan individual |
| Cuenta de ChatGPT | El uso para entrenar [se puede apagar](https://help.openai.com/en/articles/7730893-data-controls-in-chatgpt). Vale para los chats y Codex; no aclara qué pasa al usar el plan desde otra app |
| Skydive | [No guarda vídeo ni audio](https://openai.com/index/meet-skydive/) ni entrena con ello. Si salta un aviso de seguridad, puede guardar el texto de lo pedido y un resumen escrito de la pantalla |
| Google, plan gratis | [Puede usarlo](https://ai.google.dev/gemini-api/docs/pricing) para mejorar sus productos |

**El plan de GLM no se puede usar con Hexfall.** Solo admite [los programas de su lista](https://docs.z.ai/devpack/tool/others):
Pi está, Hexfall y Benson no. Con [más de tres infracciones](https://docs.z.ai/devpack/usage-policy) pueden cerrar la cuenta. Haría
falta una clave de pago por uso. El plan de MiniMax sí admite cualquier herramienta compatible.

**Decidido:** no usar la clave gratis de Google, por privacidad.

### El mismo modelo, sin que guarden nada

[OpenRouter](https://openrouter.ai/docs/guides/features/zdr) reparte las peticiones entre empresas y deja exigir que solo pasen
por las que no guardan nada. El 26 de diciembre, 39 ofrecían así DeepSeek V4.1 Flash 1214. Es lo que usa Benson en su opción
rápida. OpenRouter [tampoco guarda el contenido](https://openrouter.ai/docs/guides/privacy/data-collection) si no lo activas,
con dos salvedades: revisa todo en busca de abuso infantil y clasifica de forma anónima una pequeña muestra.

Es de pago por uso. Con un precio intermedio de esa lista (0,105 dólares por millón de tokens de entrada y 0,45 de salida), una
orden larga de las nuestras, de 16 a 27 pasos, costaría alrededor de un centavo de dólar. Es un cálculo con unos 3.500 tokens por
paso, no una factura. Pi Agent admite OpenRouter; falta comprobar que Hexfall también.

## Lo que falta para usarlo sin manos

Hexfall puede servir a personas con dificultades motoras o mayores. Hoy no llega:

| Hoy | Haría falta |
|---|---|
| Escucha al abrirse y cuando pregunta algo. Para otra orden hay que pulsar el símbolo o Ctrl derecho | Seguir escuchando, o despertar con una palabra |
| Las confirmaciones se contestan con un clic | Decir «sí» o «no» |
| Se para con el botón o con Esc dos veces | Decir «para» |
| Las respuestas solo se leen | Oírlas también |

Nada de esto está empezado. Sirve igual con cualquier motor, porque es la parte propia de Hexfall.

Queda también para más adelante tapar en cada captura las apps que elijas, antes de enviarla.

## Por dónde seguir

Es una propuesta, en este orden:

1. Pasar la lista de controles al modelo en Hexfall. Es el cambio más pequeño de los que prometen.
2. Comparar Hexfall y Benson con las mismas órdenes, el mismo modelo y el mismo juez (`pruebas/banco.py`).
3. Probar DeepSeek Harness, solo o como manos de Hexfall.
4. Si gana otro motor, ponerlo debajo de la interfaz y la voz de Hexfall. La licencia MIT lo permite si se conserva su aviso.

## Otros que hemos visto

Solo hemos leído su descripción: [DeskDive](https://github.com/lymvista/DeskDive) (Apache 2.0, para los tres sistemas),
[openSkydive](https://github.com/ThinkFlowLab/openSkydive) (Apache 2.0, también) y [Cua](https://github.com/trycua/cua) (MIT,
piezas para construir uno).
