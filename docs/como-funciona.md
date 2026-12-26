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
| `dibujo.py` | Cómo se ve todo, con Pillow. Ejecutarlo vuelve a crear `iconos/` |
| `voz.py` | Graba y transcribe con la API local de Hex, y nota cuándo has terminado de hablar |
| `tarea.py` | Una tarea de principio a fin: permisos, esperas de MiniMax, instrucciones y comprobación final |
| `raton.py` | Ejecuta cada acción: pulsa sin mover tu ratón y abre pestañas propias |
| `foco.py` | Qué hay bajo un punto y qué campo tiene el foco (UI Automation) |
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
                                          ┌─► captura + situación ─► MiniMax ─► acción
                                          │                                       │
                                          └── raton / abrir ◄── PuertaWindows ◄───┘
                                                                (¿pregunto?)
```

1. **Llega la orden.** Hablada, pasa por `tarea.entender`: MiniMax arregla palabras mal oídas y dice si iba para
   Hexfall. `suena_igual` descarta el arreglo si no se parece a lo que se oyó. Escrita, va tal cual.
2. **Cada paso.** MiniMax recibe la captura y una línea con la ventana de delante, las demás abiertas y lo que suena
   (`abrir.situacion`). Contesta con acciones.
3. **Permiso.** Cada acción pasa por `PuertaWindows`, que mira dónde va a caer antes de decidir si pregunta.
4. **Se ejecuta.** Primero sin ratón, por UI Automation. Si la app no lo admite, usa el tuyo un instante y lo devuelve.
5. **¿Hecho?** Cuando el agente dice que acabó, otra llamada a MiniMax mira la pantalla y lo comprueba, razonando a fondo.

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

- Al hacer clic en el texto, `_escribir` crea el campo, le da el foco y avisa con `"escribiendo"`. `Hexfall` apaga el
  micrófono (`a_mano`) y conserva la pregunta pendiente, si la había.
- Al acabar, `_acabar_de_escribir` devuelve el foco a tu ventana **antes** de quitar el campo; si no, Windows elige a quién dárselo.
- Solo se puede escribir en los estados de `ESCRIBIBLE`. En los demás el agente usa el teclado y se mezclarían las teclas.
- Los clics del agente llevan una marca (`MARCA_AGENTE`) y el flotante los ignora: no puede decirse que sí a sí mismo.

## La clave

Se lee de `~/.pi/agent/auth.json`, en `minimax.key`, y se deja en una variable de entorno del propio proceso. No la
escribas en `config.toml` ni la imprimas en los registros. Tiene que ser la clave del plan: con una de pago por uso
no habría cuota que enseñar.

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
| Esperar y repetir ante un 429, solo si no había llegado nada (`con_esperas`) | MiniMax corta las ráfagas; repetir a medias haría la acción dos veces |
| Pestaña nueva siempre (`_pestana_nueva`) | Sustituyó la página que se estaba viendo |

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

Tarda cerca de un minuto. No usan internet ni micrófono, no mueven el ratón y no gastan MiniMax; el flotante aparece un
momento en pantalla. Cada archivo se puede ejecutar suelto con el Python del motor.

| Prueba | Comprueba |
|---|---|
| `prueba_abrir.py` | Encontrar una app por su nombre |
| `prueba_cuota.py` | Qué frase sale con cada respuesta de MiniMax |
| `prueba_escucha.py` | Qué hace con lo que oye y con lo que le escribes, también al contestarle |
| `prueba_flotante.py` | La ventana real: botones, campo, foco y que no salga en capturas |
| `prueba_permisos.py` | Qué acciones preguntan, cuáles siguen y cuáles se bloquean |
| `prueba_sitio.py` | Que no escriba en una ventana tuya que no ha elegido |
| `prueba_tarea_vieja.py` | Que una tarea antigua no se cuele |
| `prueba_voz.py` | Cuándo empieza y termina una frase |

Para probar a mano, con el Python de `motor\PFiles64\Freefall\brain\python\python.exe`:

- `hexfall.py --orden "abre la calculadora"` hace esa orden al abrirse. Es real: usa tu PC y gasta cuota.
- `hexfall.py --callado` se abre sin escuchar.
- `HEXFALL_VISIBLE=1` deja que salga en las capturas.
- `HEXFALL_NOMBRE=Otro` abre una copia que no se cruza con la que tengas abierta.
