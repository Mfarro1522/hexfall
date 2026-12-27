# Hexfall

Un asistente flotante para Windows. Habla o escribe una orden, sigue cada paso y decide cuándo puede actuar en tu PC.

![El símbolo azul de Hexfall y la barra en modo claro y oscuro al escuchar, escribir y trabajar](docs/barra.png)

Usa la API de tu LLM favorito para interpretar la pantalla. Para empezar, recomendamos un **modelo Flash con visión** de tu proveedor, pensado para responder rápido en cada paso.

## Referencias del proyecto

- **Hex** transcribe la voz en tu equipo. [Repositorio de Hex](https://github.com/anomalyco/hex)
- **Freefall** ejecuta las acciones en Windows. [Repositorio de Freefall](https://github.com/walidboulanouar/freefall)
- **Pi Agent** aporta el catálogo de modelos y guarda la clave de tu proveedor. [Repositorio de Pi](https://github.com/earendil-works/pi)

Puedes consultar [cómo funciona Hexfall por dentro](docs/como-funciona.md) y [la comparación con Skydive y otros proyectos](docs/investigacion.md).

## Instalar

Necesitas Windows 10 (2004 o posterior) u 11, Pi Agent y acceso a un modelo con visión.

1. Clona el repositorio o abre tu copia actualizada de `main`.

   ```powershell
   git clone https://github.com/Mfarro1522/hexfall.git
   Set-Location hexfall
   ```

2. En PowerShell, dentro de ella:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\instalar.ps1
   ```

   Descarga el motor de Python (del instalador oficial de Freefall) y Hex, comprueba la huella de cada
   descarga y pone **Hexfall** en Inicio. No pide administrador. Si algo ya estaba, no lo repite.
3. Abre Hex una vez para que descargue su modelo de voz (739 MB) y elige tu micrófono.
4. [Configura la API de tu modelo](#usar-la-api-de-tu-modelo), luego abre **Hexfall** desde Inicio.

**Si mueves la carpeta**, el acceso de Inicio se queda apuntando a la vieja. Se arregla ejecutando `acceso.ps1`
desde la nueva (si lo tenías anclado a la barra, desánclalo y vuelve a anclarlo).

## Usar la API de tu modelo

1. Abre Pi Agent y usa `/login` para guardar la clave de API de tu proveedor. [Guía de autenticación de Pi](https://docs.earendil.com/pi/latest/providers)
2. Ejecuta `pi --list-models` y elige un modelo que acepte imágenes. Hexfall admite los formatos Anthropic Messages, Chat Completions compatible con OpenAI y OpenAI Responses.
3. En `config.toml`, pon `provider = "pi:proveedor/modelo"`, reemplazando `proveedor/modelo` por el identificador que muestra Pi. La clave se configura en Pi.

La configuración de fábrica usa DeepSeek Flash servido por MiniMax. Al seleccionar otro modelo en `provider`, Hexfall usa la API del proveedor elegido.

## Usar

Al abrirse, Hexfall prepara el micrófono. Cuando veas **Escuchando**, habla. Los tres trazos del símbolo responden al volumen de tu voz. Después de unos segundos en reposo, solo queda el símbolo flotante.

| Quieres | Haz |
|---|---|
| Hablarle | Habla y haz una pausa. Para terminar antes o iniciar otra orden, pulsa el símbolo azul o el icono de la barra de tareas |
| Hablarle con ruido alrededor | Mantén **Ctrl derecho** mientras hablas: así sabe que es para él |
| Escribirle | Haz clic en «Habla o escribe…». El micrófono se apaga. **Enter** la envía, **Esc** la quita |
| Contestar a una pregunta | Hablando o escribiendo, igual que una orden. Si no contestas, la pregunta se queda ahí |
| Pararlo | Botón **Parar**, o **Esc** dos veces seguidas |
| Moverlo | Arrástralo: recuerda el sitio |
| Ver los registros o salir | Abre el menú **…** o haz clic derecho en el flotante |

Pídele la tarea completa, no los pasos: «busca el tráiler de Dune en YouTube y ponlo», no «abre Chrome».
Mientras trabaja puedes mover el ratón; un clic o una tecla tuya lo pausan. No se le puede escribir hasta que acabe.

### Estados

La barra sigue el tema claro u oscuro de Windows. Junto al nombre de Hexfall aparece el estado actual.

| Color | Qué pasa |
|---|---|
| Gris | En reposo o conectando el micrófono |
| Azul | Escucha tu voz o recibe texto. El micrófono se apaga al escribir |
| Ámbar | Transcribe, piensa o comprueba |
| Coral | Está usando el PC |
| Violeta | Pide confirmación. Si la cuenta atrás llega a cero, rechaza la acción |
| Verde | Terminó y lo comprobó |
| Rojo | Algo falló |

### Cuota

Si usas un modelo del plan de MiniMax, en la parte inferior de la barra ves cuánto te queda y hasta cuándo. De los límites de 5 horas y semanal, muestra el que tengas más cerca de agotar. DeepSeek solo gasta del semanal. Por debajo del 20 % se pone ámbar y por debajo del 5 %, rojo.
La cuota es de todo tu plan, así que también baja con lo que gastes en otros programas. Si MiniMax no contesta, no sale nada.

### Lo que no hace

- Lo que ya tenías abierto es tuyo: no escribe ahí si antes no ha elegido esa ventana, y para navegar abre una pestaña nueva.
- No sustituye texto seleccionado de un documento sin preguntar.
- Sin tu «Sí» no envía, no borra, no paga y no escribe contraseñas. Si no contestas en un minuto, es que no.
- No da a «Me gusta», «Suscribirse» ni «Seguir» si no se lo has pedido, y no guarda archivos por su cuenta.

Son frenos, no garantías: el modelo se puede equivocar. No lo dejes solo con algo que no puedas deshacer.

## Ajustes

Están en `config.toml`, y se leen en cada tarea:

| Ajuste | Para qué |
|---|---|
| `provider` | El modelo con visión y el nombre que usa Pi Agent, `pi:proveedor/modelo`. [Cuáles probamos](#qué-modelo-elegir) |
| `reasoning_effort` | Cuánto razona cada paso: `low`, `medium` o `high`. Este se lee al abrir Hexfall |
| `max_turns`, `max_seconds` | Cuándo rendirse: 40 pasos o 15 minutos |
| `confirmations` | Déjalo en `true`: es lo que pregunta antes de enviar, borrar o pagar |

## Qué modelo elegir

Esta tabla recoge las pruebas de Hexfall del 26 de diciembre de 2026. Los tiempos de YouTube vienen de una o dos ejecuciones por tarea. Para GLM hicimos una prueba aparte con capturas. [Cómo repetir las pruebas](docs/como-funciona.md#con-modelos-de-verdad)

| Modelo en Pi Agent | Copiar el primer comentario al Bloc de notas | Poner una canción |
|---|---|---|
| `pi:minimax/DeepSeek-Flash` (predeterminado) | 79 y 137 s | 52 s |
| `pi:openai/gpt-6-luna` | 47 s. En otra prueba tardó 74 s y copió un número de más | 22 s |
| `pi:openai/gpt-6.2-sol` | 35 y 36 s | Rechazó la orden |
| `pi:zai/glm-5.3-flash` | Solo se probó con capturas sueltas y apuntó bien | Sin prueba completa |

Para probar GLM con tu propia clave, usa la API general de Z.ai con pago por uso. [API de Z.ai](https://docs.z.ai/guides/overview/quick-start), [condiciones del GLM Coding Plan](https://docs.z.ai/devpack/tool/others)

## Qué sale del PC

| A dónde | Qué |
|---|---|
| La empresa del modelo elegido, durante una tarea | Capturas de **toda la pantalla**, la orden, el título de la ventana de delante, qué otras apps hay abiertas o sonando y el texto que copie. Al terminar, también el del documento que quede delante en el Bloc de notas, Notepad++ o Word |
| La misma, al hablarle | El texto de lo que has dicho, para arreglar lo mal oído. El sonido no sale del PC |
| MiniMax, para la cuota | Solo la clave, y solo si usas un modelo suyo |

Qué puede hacer cada empresa con ello está en la [investigación](docs/investigacion.md#qué-hacen-con-lo-que-reciben). Antes de pedirle algo, cierra lo que no quieras que se vea. Hexfall no aparece en las capturas, tampoco en las que hagas tú.

La clave se lee de Pi Agent y solo se tiene en memoria. En `registros/` se queda, sin salir del PC, lo que pediste, lo que
hizo el agente y cuánto tardó; no guarda capturas ni el texto que escribe o copia. Nada los borra solos: puedes vaciar la carpeta cuando quieras.

## Si algo no va

| Ves | Prueba |
|---|---|
| Desde Inicio no se abre | ¿Moviste la carpeta? Ejecuta `acceso.ps1` desde la nueva |
| «No encuentro la clave de…» o «La sesión de… ha caducado» | Entra en esa empresa desde Pi Agent y vuelve a abrir Hexfall |
| «Pi Agent no tiene el modelo…» o «… no ve imágenes» | Elige otro en `provider`. Los que tienes: `pi --list-models` |
| «… no acepta la clave» | Revisa en Pi Agent que la clave esté vigente y corresponda a la API o al plan del proveedor elegido |
| «Tu cuenta de… no tiene saldo» | Recárgala o elige otro modelo |
| «… tiene tu plan al límite» | Mira tu cuota. Si te queda, son demasiadas peticiones seguidas: espera un minuto |
| «Falta Hex» o «Hex no está listo» | Ejecuta `instalar.ps1`, o abre Hex y revisa el micrófono. Mientras, escríbele |
| «No te he oído» | Mira en Hex que el micrófono sea el tuyo. O haz clic ahí y escribe |
| Oye mal los nombres | Añádelos a la lista de palabras de Hex, o escríbelos |
| «Me atasqué» o «Me quedé sin pasos» | Divide la tarea en dos |
| Otra cosa | En **…** elige **Ver registros** y abre el `.log` más reciente |

## Contribuir

Haz un fork de Hexfall, crea una rama y abre un pull request contra `main`. Las correcciones de documentación y las mejoras pequeñas también cuentan. En el PR, explica qué cambió, cómo lo probaste y, si afecta a la interfaz, incluye una captura. Para preparar el entorno y ejecutar las pruebas, consulta la [guía técnica](docs/como-funciona.md#pruebas).

### Ideas para un PR

- [ ] **Mejorar las respuestas.** Mostrar qué hizo Hexfall, qué pudo comprobar y qué quedó pendiente. Empieza por un caso en `tarea.py`, como una tarea completada a medias.
- [ ] **Mejorar las instrucciones del agente.** Revisar cuándo debe pedir una aclaración o una confirmación. Añadir ejemplos de órdenes ambiguas y comprobar que el agente espera la respuesta antes de actuar.
- [ ] **Añadir un menú de aplicaciones.** Usar la lógica de `abrir.py` para mostrar las aplicaciones instaladas, filtrarlas por nombre y abrir la elegida desde la barra con el teclado o el ratón.
- [ ] **Probar una integración con Claude.** Crear un adaptador opcional para enviar una orden de texto y mostrar la respuesta o el error en la barra. [Claude Agent SDK](https://code.claude.com/docs/en/agent-sdk/overview)
- [ ] **Probar una integración con OpenAI y Codex.** Hacer una prueba de concepto con el inicio de sesión oficial de ChatGPT para cuentas con acceso a Codex. Para una integración por consumo, probar la API de OpenAI con una clave de API. [Codex SDK](https://learn.chatgpt.com/docs/codex-sdk), [autenticación de Codex](https://learn.chatgpt.com/docs/auth), [Responses API](https://developers.openai.com/api/docs/guides/migrate-to-responses)
- [ ] **Conectar una API de uso común.** Empezar con una consulta de solo lectura, como listar los issues abiertos de un repositorio de GitHub o mostrar el siguiente evento de Google Calendar. Documentar los permisos necesarios y mostrar un mensaje claro si falla la consulta.

## Licencias

`nucleo/` es Freefall (MIT) y Hex (Anomaly, MIT) se instala aparte. Sus licencias están en `licencias/`.
