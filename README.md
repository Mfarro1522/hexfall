# Hexfall

Un compañero flotante para Windows: le dices o le escribes algo y lo hace en tu PC.
Usa la API de tu LLM favorito para interpretar la pantalla. Para empezar, recomendamos un **modelo Flash con visión** de tu proveedor, pensado para responder rápido en cada paso.

![La barra de Hexfall: escuchando, escribiendo y trabajando](docs/barra.png)

## Referencias del proyecto

- **Hex** transcribe la voz en tu equipo. [Repositorio de Hex](https://github.com/anomalyco/hex)
- **Freefall** ejecuta las acciones en Windows. [Repositorio de Freefall](https://github.com/walidboulanouar/freefall)
- **Pi Agent** aporta el catálogo de modelos y guarda la clave de tu proveedor. [Repositorio de Pi](https://github.com/earendil-works/pi)

Puedes consultar [cómo funciona Hexfall por dentro](https://github.com/Mfarro1522/hexfall/blob/modelos-logo-e-investigacion/docs/como-funciona.md) y [la comparación con Skydive y otros proyectos](https://github.com/Mfarro1522/hexfall/blob/modelos-logo-e-investigacion/docs/investigacion.md).

## Instalar la versión con varios proveedores

Necesitas Windows 10 (2004 o posterior) u 11, Pi Agent y acceso a la API de un modelo con visión. Clona la [rama con soporte para varios proveedores](https://github.com/Mfarro1522/hexfall/tree/modelos-logo-e-investigacion) y ejecuta el instalador desde PowerShell.

```powershell
git clone --branch modelos-logo-e-investigacion https://github.com/Mfarro1522/hexfall.git
Set-Location hexfall
powershell -ExecutionPolicy Bypass -File .\instalar.ps1
```

Abre Hex una vez para descargar el modelo de voz y elegir el micrófono. [Configura la API de tu modelo](#usar-la-api-de-tu-modelo) y luego abre **Hexfall** desde Inicio.

## Usar la API de tu modelo

1. Abre Pi Agent y usa `/login` para guardar la clave de API de tu proveedor. [Guía de autenticación de Pi](https://docs.earendil.com/pi/latest/providers)
2. Ejecuta `pi --list-models` y elige un modelo que acepte imágenes. Hexfall admite los formatos Anthropic Messages, Chat Completions compatible con OpenAI y OpenAI Responses.
3. En `config.toml`, pon `provider = "pi:proveedor/modelo"`, reemplazando `proveedor/modelo` por el identificador que muestra Pi. La clave se configura en Pi.

La configuración de fábrica usa DeepSeek Flash servido por MiniMax. Al seleccionar otro modelo en `provider`, Hexfall usa la API del proveedor elegido.

## Qué modelo elegir

Esta tabla recoge las pruebas de Hexfall del 26 de diciembre de 2026. Los tiempos de YouTube vienen de una o dos ejecuciones por tarea. Para GLM hicimos una prueba aparte con capturas. [Cómo repetir las pruebas](https://github.com/Mfarro1522/hexfall/blob/modelos-logo-e-investigacion/docs/como-funciona.md#con-modelos-de-verdad)

| Modelo en Pi Agent | Copiar el primer comentario al Bloc de notas | Poner una canción |
|---|---|---|
| `pi:minimax/DeepSeek-Flash` (predeterminado) | 79 y 137 s | 52 s |
| `pi:openai/gpt-6-luna` | 47 s. En otra prueba tardó 74 s y copió un número de más | 22 s |
| `pi:openai/gpt-6.2-sol` | 35 y 36 s | Rechazó la orden |
| `pi:zai/glm-5.3-flash` | Solo se probó con capturas sueltas y apuntó bien | Sin prueba completa |

Para probar GLM con tu propia clave, usa la API general de Z.ai con pago por uso. [API de Z.ai](https://docs.z.ai/guides/overview/quick-start), [condiciones del GLM Coding Plan](https://docs.z.ai/devpack/tool/others)

<details>
<summary>Guía de la versión de main con MiniMax</summary>

## Instalar

Necesitas Windows 10 (2004 o posterior) u 11, un plan de MiniMax y [Pi Agent](docs/como-funciona.md#la-clave) con su clave puesta.

1. Copia o clona esta carpeta donde quieras tenerla.
2. En PowerShell, dentro de ella:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\instalar.ps1
   ```

   Descarga el motor de Python (del instalador oficial de Freefall) y Hex, comprueba la huella de cada
   descarga y pone **Hexfall** en Inicio. No pide administrador. Si algo ya estaba, no lo repite.
3. Abre Hex una vez para que descargue su modelo de voz (739 MB) y elige tu micrófono.
4. Busca **Hexfall** en Inicio y ánclalo a la barra de tareas.

**Si mueves la carpeta**, el acceso de Inicio se queda apuntando a la vieja. Se arregla ejecutando `acceso.ps1`
desde la nueva (si lo tenías anclado a la barra, desánclalo y vuelve a anclarlo).

## Usar

Al abrirse ya escucha.

| Quieres | Haz |
|---|---|
| Hablarle | Habla y calla: empieza solo. Para otra orden, pulsa el hexágono o su icono de la barra |
| Hablarle con ruido alrededor | Mantén **Ctrl derecho** mientras hablas: así sabe que es para él |
| Escribirle | Haz clic en «Habla o escribe…». El micrófono se apaga. **Enter** la envía, **Esc** la quita |
| Contestar a una pregunta | Hablando o escribiendo, igual que una orden. Si no contestas, la pregunta se queda ahí |
| Pararlo | Botón **Parar**, o **Esc** dos veces seguidas |
| Moverlo | Arrástralo: recuerda el sitio |
| Ver los registros o salir | Botón derecho |

Pídele la tarea completa, no los pasos: «busca el tráiler de Dune en YouTube y ponlo», no «abre Chrome».
Mientras trabaja puedes mover el ratón; un clic o una tecla tuya lo pausan. No se le puede escribir hasta que acabe.

### Colores

| Color | Qué pasa |
|---|---|
| Gris | En reposo, o te lee |
| Verde azulado | Escucha |
| Ámbar | Piensa o comprueba |
| Coral | Está usando el PC |
| Violeta | Pregunta (antes de enviar, borrar, pagar, escribir claves o perder texto) |
| Verde | Terminó y lo comprobó |
| Rojo | Algo falló |

### Cuota

Debajo de la barra ves cuánto te queda del plan de MiniMax y hasta cuándo. Hay un límite de 5 horas y otro
semanal: enseña el que tengas más cerca de acabarse. Por debajo del 20 % se pone ámbar y por debajo del 5 %, rojo.
La cuota es de todo tu plan, así que también baja con lo que gastes en otros programas. Si MiniMax no contesta, no sale nada.

### Lo que no hace

- Lo que ya tenías abierto es tuyo: no escribe ahí si antes no ha elegido esa ventana, y para navegar abre una pestaña nueva.
- No sustituye texto seleccionado de un documento sin preguntar.
- Sin tu «Sí» no envía, no borra, no paga y no escribe contraseñas. Si no contestas en un minuto, es que no.

Son frenos, no garantías: el modelo se puede equivocar. No lo dejes solo con algo que no puedas deshacer.

## Ajustes

Están en `config.toml`, y se leen en cada tarea:

| Ajuste | Para qué |
|---|---|
| `provider` | El modelo. Cambia solo lo que va tras `anthropic:` (`MiniMax-M3.1-Flash` es rápido; `MiniMax-M4` gasta más) |
| `reasoning_effort` | Cuánto razona cada paso: `low`, `medium` o `high`. Este se lee al abrir Hexfall |
| `max_turns`, `max_seconds` | Cuándo rendirse: 40 pasos o 15 minutos |
| `confirmations` | Déjalo en `true`: es lo que pregunta antes de enviar, borrar o pagar |

## Qué sale del PC

| A dónde | Qué |
|---|---|
| MiniMax, durante una tarea | Capturas de **toda la pantalla**, la orden, el título de la ventana de delante y qué otras apps hay abiertas o sonando |
| MiniMax, al hablarle | El texto de lo que has dicho, para arreglar lo mal oído. El sonido no sale del PC |
| MiniMax, para la cuota | Solo la clave |

Antes de pedirle algo, cierra lo que no quieras que se vea. Hexfall no aparece en las capturas, tampoco en las que hagas tú.

La clave se lee de Pi Agent y solo se tiene en memoria. En `registros/` se queda, sin salir del PC, lo que pediste, lo que
hizo el agente y cuánto tardó; no guarda capturas ni el texto que escribe. Nada los borra solos: puedes vaciar la carpeta cuando quieras.

## Si algo no va

| Ves | Prueba |
|---|---|
| Desde Inicio no se abre | ¿Moviste la carpeta? Ejecuta `acceso.ps1` desde la nueva |
| «No encuentro la clave de MiniMax en Pi Agent» | Pon la clave de MiniMax en Pi Agent y vuelve a abrir Hexfall |
| «MiniMax no acepta la clave» | Ha caducado o es de otro tipo: tiene que ser la del plan |
| «MiniMax tiene tu plan al límite» | Mira la cuota. Si te queda, son demasiadas peticiones seguidas: espera un minuto |
| «Falta Hex» o «Hex no está listo» | Ejecuta `instalar.ps1`, o abre Hex y revisa el micrófono. Mientras, escríbele |
| «No te he oído» | Mira en Hex que el micrófono sea el tuyo. O haz clic ahí y escribe |
| Oye mal los nombres | Añádelos a la lista de palabras de Hex, o escríbelos |
| «Me atasqué» o «Me quedé sin pasos» | Divide la tarea en dos |
| Otra cosa | Botón derecho, **Ver registros**: abre el `.log` más reciente |

</details>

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
