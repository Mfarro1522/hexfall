# Cómo funciona Hexfall por dentro

Para quien vaya a cambiar el código. Para usarlo basta el [README](../README.md).

## La idea

Hexfall es una capa fina de Python sobre Freefall. `nucleo/` es Freefall **sin tocar**; todo lo propio se engancha
desde fuera, en `tarea.instalar()` y `raton.crear()`. Así se puede cambiar `nucleo/` por una versión nueva sin perder nada.

No hay dependencias que instalar: usa el Python y las librerías que trae el motor de Freefall (`motor/`), y habla con
Windows por `ctypes`.

## Las piezas

| Archivo | Qué hace |
|---|---|
| `hexfall.py` | El programa. Une la voz, el flotante y la tarea, y lleva la fase en la que está |
| `ventana.py` | Las ventanas: el flotante (que es también el icono de la barra), el puntero y el campo para escribir |
| `dibujo.py` | Compone la barra, los controles y el puntero con Pillow. Ejecutarlo vuelve a crear `iconos/` |
| `marca.py` | Genera el cristal del logo y dibuja los tres trazos según el volumen de la voz |
| `voz.py` | Graba y transcribe con la API local de Hex, y nota cuándo has terminado de hablar |
| `tarea.py` | Una tarea de principio a fin: permisos, esperas, instrucciones, memoria entre pasos y comprobación final |
| `modelos.py` | Habla con cualquier modelo de Pi Agent, en el formato que pida cada uno |
| `lineas.py` | Limpia lo que escribe el modelo antes de leerlo como órdenes |
| `copiar.py` | El portapapeles y el texto exacto de una zona de la pantalla |
| `raton.py` | Ejecuta cada acción: pulsa sin mover tu ratón y abre pestañas propias |
| `foco.py` | Qué hay bajo un punto, qué campo tiene el foco y qué texto hay en una ventana (UI Automation) |
| `abrir.py` | Abre apps, carpetas y páginas, y dice qué ventana hay delante |
| `sonido.py` | Qué apps están sonando. Solo mira el volumen |
| `cuota.py` | Cuánto queda del plan de MiniMax |
| `config.toml` | Los ajustes, en el formato de Freefall |
| `instalar.ps1`, `acceso.ps1` | Preparar un PC y poner el acceso de Inicio |
| `nucleo/` | Freefall. De qué commit salió, en `nucleo/ORIGEN.txt` |
| `motor/`, `registros/`, `descargas/` | Se crean en cada PC; no van al repo |

## Qué pasa con una orden

```
 voz ──► voz.oir ──► tarea.entender ──┐
                     (arregla lo mal  │
                      oído)           ├──► hexfall.hacer ──► tarea.hacer ──► resultado
 escrita ──► ventana (campo) ─────────┘                          │
             (va tal cual)                                       ▼
                                          ┌─► captura + situación ─► modelo ──► acción
                                          │                                       │
                                          └── raton / abrir ◄── PuertaWindows ◄───┘
                                                                (¿pregunto?)
```

1. **Llega la orden.** Hablada, pasa por `tarea.entender`: el modelo arregla palabras mal oídas y dice si iba para
   Hexfall. `suena_igual` descarta el arreglo si no se parece a lo que se oyó. Escrita, va tal cual.
2. **Cada paso.** El modelo no recuerda nada del anterior. Recibe la captura, lo que se ha hecho hasta ahora paso a paso
   (`contexto`), la ventana de delante, las demás abiertas y lo que suena (`abrir.situacion`), y qué botón pulsó de verdad
   la última vez. Contesta con acciones.
3. **Permiso.** Cada acción pasa por `PuertaWindows`, que mira dónde va a caer antes de decidir si pregunta.
4. **Se ejecuta.** Primero sin ratón, por UI Automation. Si la app no lo admite, usa el tuyo un instante y lo devuelve.
5. **¿Hecho?** Cuando el agente dice que acabó, otra llamada al modelo lo comprueba, razonando a fondo. Además de la pantalla
   ve lo que se copió, de qué zona, qué había justo antes en la página y el texto entero del documento (`Cerebro.pruebas`).
   Si tarda más de 7 segundos se pregunta también deprisa, y vale lo primero que llegue.

## Hilos y fases

- **Ventanas** (el principal, `Interfaz.bucle`): dibuja y recibe clics. Nunca espera a nada.
- **Trabajo** (`Hexfall.trabajar`): saca de `cola` lo que hay que hacer y lo hace de uno en uno.
- **Tecla** (`vigilar_tecla`): mira si mantienes Ctrl derecho.
- Otros cortos: la cuota, la lista de apps y el latido de la grabación.

Los clics llegan a `Hexfall.tocar` en el hilo de ventanas: ahí solo se pone algo en `cola` o se activa un `Event`.
Desde los demás hilos se usan `ui.poner`, `ui.preguntar`, `ui.nivel`, `ui.repintar` y `ui.quitar_campo`.

`fase` es `quieto`, `escuchando`, `mostrando`, `trabajando` o `sin clave`. Una orden solo empieza en `quieto`.

## El flotante y el campo

El flotante es una ventana por capas que no toma el foco: así las teclas del agente siguen yendo a tu app. Una ventana
de ese tipo no puede contener controles, por eso el campo para escribir es **otra ventana**, colocada justo encima del
hueco de la barra y de su mismo color.

La barra usa los colores del sistema y se adapta a la escala de la pantalla. `dibujo.flotante` devuelve una imagen y las zonas de clic de esa misma composición. La animación se superpone sobre una copia de la parte fija, de modo que la onda de voz no mueve las zonas de clic. Al quedar en reposo se recoge hasta mostrar solo el símbolo.

El cristal se calcula al generar los iconos y queda guardado en `iconos/cristal.png`. En cada nivel de voz solo se vuelven a dibujar los trazos centrales. Para regenerar el PNG de la marca y los iconos de Windows, ejecuta `.\motor\PFiles64\Freefall\brain\python\python.exe -I -B dibujo.py` desde la raíz del proyecto.

El acceso de Inicio, la clase de la ventana y el botón de la barra de tareas comparten `iconos/hexfall.ico`. Antes de mostrar el flotante, `ventana._identidad_barra` fija la identidad `Hexfall.App` y el [icono que usará Windows al anclar la app](https://learn.microsoft.com/windows/win32/properties/props-system-appusermodel-relaunchiconresource). Los estados de trabajo y aviso añaden una insignia al icono de la ventana. Tras cambiar de icono, `acceso.ps1` actualiza Inicio y las copias ancladas que apuntan a esta instalación.

La conexión al micrófono, la escucha y la transcripción tienen estados separados. Cuando la API confirma que el dictado es nuestro, `voz.oir` avisa a la interfaz del PID de Hex. Mientras escucha, la barra oculta el indicador duplicado únicamente si coincide con la ventana `hex-hud` de ese proceso y tiene el estilo de ventana sin activación. Si Hex cambia la ventana o no facilita el PID, se mantienen los dos indicadores. La preferencia de Hex para sus propios dictados se conserva.

- Al hacer clic en el texto, `_escribir` crea el campo, le da el foco y avisa con `"escribiendo"`. `Hexfall` apaga el
  micrófono (`a_mano`) y conserva la pregunta pendiente, si la había.
- Al acabar, `_acabar_de_escribir` devuelve el foco a tu ventana **antes** de quitar el campo; si no, Windows elige a quién dárselo.
- Solo se puede escribir en los estados de `ESCRIBIBLE`. En los demás el agente usa el teclado y se mezclarían las teclas.
- Los clics del agente llevan una marca (`MARCA_AGENTE`) y el flotante los ignora: no puede decirse que sí a sí mismo.

## El modelo y su clave

`provider` es `pi:empresa/modelo`, con los nombres de Pi Agent. `modelos.ficha` busca el modelo en su catálogo
(`~/.pi/agent/models-store.json`): formato, dirección, niveles de razonamiento y si ve imágenes. Hay tres formatos:

| Formato | Quién | Cómo contesta |
|---|---|---|
| `anthropic-messages` | MiniMax y los que sirve, como DeepSeek | Con las órdenes escritas |
| `openai-completions` | Z.ai y casi todos los demás | Con las órdenes escritas |
| `openai-responses` | OpenAI | Llamando a la herramienta `run`, con las órdenes en una lista |

La diferencia importa. GPT‑6 Luna, con las órdenes como texto suelto, las repetía, las mezclaba con prosa o no mandaba
nada; con la herramienta contesta limpio y en la mitad de tiempo. A MiniMax y DeepSeek les pasa al revés: con la
herramienta a veces contestan las dos cosas, y se haría dos veces.

La clave sale de `~/.pi/agent/auth.json`. Si es una sesión iniciada (OpenAI) y le queda poco, la renueva el propio Pi con
`pi auth print-bearer-token`. No la escribas en `config.toml`, no la imprimas y no la pongas en el entorno: lo heredarían
las apps que se abren. Con MiniMax tiene que ser la del plan: con una de pago por uso no habría cuota que enseñar.

`FREEFALL_PROVIDER=pi:openai/gpt-6-luna` cambia de modelo para una prueba, sin tocar `config.toml`.

## Copiar texto

Seleccionar arrastrando depende de la puntería y corta lo que la página esconde tras «Leer más». La orden
`copy X Y W H` le pide a Windows el texto de esa caja (`copiar.de_zona`) y lo deja en el portapapeles, entero. El paso
termina ahí: en el siguiente, el modelo ve qué se copió y **qué hay justo antes en la página, aunque ya no se vea**. Es lo que
le permite saber si de verdad es «el primer comentario» y no el primero que quedaba a la vista.

## La cuota

`cuota.leer` llama a `https://api.minimax.io/backend/account/token_plan/remains_percent` ([documentación](https://platform.minimax.io/docs/m-plan/usage-rules)).
No es una llamada al modelo. `cuota.resumen` se queda con el límite que antes se acaba; M4 y DeepSeek solo gastan del semanal.

Se pide al escuchar, al escribir y al terminar una tarea, como mucho cada 20 segundos, en un hilo aparte. Si falla, se
quita de la barra en vez de enseñar un dato viejo, y queda una línea en el registro.

## Decisiones que conviene no deshacer

Casi todas vienen de un fallo real:

| Regla | Por qué |
|---|---|
| No escribir en ventanas que ya estaban abiertas si no las ha elegido (`_fuera_de_sitio`) | Escribió una búsqueda en otra app |
| Preguntar antes de pisar texto seleccionado (`perderia_texto`) | Reemplazó una nota sin guardar |
| La lista de tareas solo en memoria (`solo_esta_tarea`) | Retomó una tarea vieja al acabar la nueva |
| Comprobar el final con el modelo, no con el decisor local | El local da por bueno cualquier final |
| Esperar y repetir ante un 429 o una respuesta vacía, solo si no había llegado nada (`con_esperas`) | MiniMax corta las ráfagas; repetir a medias haría la acción dos veces |
| Pestaña nueva siempre (`_pestana_nueva`) | Sustituyó la página que se estaba viendo |
| Calibrar la rueda (`eventos.SCROLL_PX_PER_LINE`) | La página bajaba el doble de lo pedido y se saltaba lo que buscaba |
| Bajar como mucho una pantalla por paso | Encadenaban cinco sin mirar y tomaban por primero lo primero que veían |
| Mirar lo copiado antes de pegarlo | Pegaban el segundo comentario |
| Avisar si `ctrl+c` no copió nada | Pegaba lo que hubiera de antes en el portapapeles |
| Decir qué botón se pulsó (`pulsado`) y no tocar «Me gusta» sin que lo pidan (`REACCION`) | Le dio seis veces creyendo abrir los comentarios |
| No pulsar tras un `scroll` u `open` del mismo paso | Las coordenadas eran de la pantalla anterior |
| Rechazar en voz alta un verbo que no existe (`lineas.py`) | Freefall se lo saltaba y hacía el resto, que contaba con él |
| Un `say` que no pregunta nada no acaba la tarea (`_asked`) | Luna pensaba en voz alta y lo dejaba a medias |

## Versiones

Hexfall mira a qué commit apunta `main` al recibir una orden. Si no es el mismo que al abrirse, se vuelve a abrir solo
con el código nuevo y sigue con esa orden. Consecuencias: los cambios sin commit no se cargan hasta que lo cierres y
lo abras, y un commit en `main` se aplica en la siguiente orden, así que pasa antes las pruebas.

Para actualizar Freefall: copia su `src/freefall` en `nucleo/freefall`, apunta el commit en `nucleo/ORIGEN.txt` y pasa
las pruebas. Lo que se rompe suele ser algún nombre de los que engancha `tarea.instalar`.

## Pruebas

```powershell
.\pruebas\probar.cmd
```

Van todas a la vez y tardan cerca de medio minuto. No usan internet ni micrófono, no mueven el ratón y no gastan cuota; el
flotante aparece un momento en pantalla. Cada
archivo se puede ejecutar suelto con el Python del motor.

| Prueba | Comprueba |
|---|---|
| `prueba_abrir.py` | Encontrar una app por su nombre |
| `prueba_cuota.py` | Qué frase sale con cada respuesta de MiniMax |
| `prueba_dibujo.py` | Áreas de clic y composición en ambos temas al 100, 125, 150 y 200 %, y tamaños de los iconos |
| `prueba_escucha.py` | Qué hace con lo que oye y con lo que le escribes, también al contestarle |
| `prueba_final.py` | La pregunta de «¿está hecho?», y que una respuesta lenta no estropee un trabajo bien hecho |
| `prueba_flotante.py` | La ventana real: botones, campo, foco y que no salga en capturas |
| `prueba_lineas.py` | Cómo se lee lo que escribe cada modelo, con respuestas de registros reales |
| `prueba_modelos.py` | Qué se manda a cada empresa y con qué clave |
| `prueba_permisos.py` | Qué acciones preguntan, cuáles siguen y cuáles se bloquean |
| `prueba_sitio.py` | Que no escriba en una ventana tuya que no ha elegido, que copie y pegue lo que toca y que no pulse a ciegas |
| `prueba_tarea_vieja.py` | Que una tarea antigua no se cuele |
| `prueba_voz.py` | Cuándo empieza y termina una frase |

### Con modelos de verdad

`pruebas/banco.py` da órdenes escritas a Hexfall con los modelos que le digas y comprueba el resultado por su cuenta,
leyendo las ventanas, sin fiarse de lo que diga el modelo:

```powershell
.\motor\PFiles64\Freefall\brain\python\python.exe -I -B -X utf8 pruebas\banco.py --modelos minimax/DeepSeek-Flash,zai/glm-5.3-flash --ordenes comentario,pon --veces 2
```

Usa tu pantalla y gasta cuota: mejor cuando no estés usando el PC. Navega en un Edge aparte con un perfil vacío, que se borra
al acabar, así que no toca tu sesión ni tus pestañas (`--navegador brave` usa otro). Pero el modelo ve **toda la pantalla**:
cierra antes lo que no quieras que vea. Cada orden espera a que lleves un rato sin tocar nada; si tocas algo, se corta y se
repite después. `--lista` enseña las órdenes y
`--app otra\carpeta` prueba otra versión, para comparar. Si cambias algo por un modelo, pasa los demás: casi todo lo que
parecía culpa de uno les pasaba a todos.

Para probar a mano, con el Python de `motor\PFiles64\Freefall\brain\python\python.exe`:

- `hexfall.py --orden "abre la calculadora"` hace esa orden al abrirse. Es real: usa tu PC y gasta cuota.
- `hexfall.py --callado` se abre sin escuchar.
- `HEXFALL_VISIBLE=1` deja que salga en las capturas.
- `HEXFALL_NOMBRE=Otro` abre una copia que no se cruza con la que tengas abierta.
