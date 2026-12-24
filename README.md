# Freefall (uso propio)

Le dices una tarea, de voz o escrita, y la hace en tu PC con tu ratón y tu teclado.

| Pieza | Qué hace | De quién es |
|---|---|---|
| `nucleo/` | Mira la pantalla, planifica y actúa | [Freefall](https://github.com/walidboulanouar/freefall), MIT, sin cambios |
| Hex | Escucha y transcribe en este PC | [Hex](https://github.com/anomalyco/hex) de Anomaly, MIT, se instala aparte |
| `lanzador.py` | Une todo: MiniMax, permisos, verificación final | propio |
| `foco.py` | Lee qué campo está activo en Windows | propio |
| `voz.py` | La tecla para hablar y la conexión con Hex | propio |

## Usar

1. `instalar.ps1` una vez en cada PC.
2. Abre `Freefall.cmd`. Mantén **Ctrl derecho**, di la orden y suelta. O escríbela.
3. Esc dos veces lo para todo.

El modelo se cambia en `config.toml` y la tecla en `voz.toml`. La clave de MiniMax se lee de
Pi Agent (`~/.pi/agent/auth.json`) y nunca se guarda aquí.

## Qué sale del PC

Mientras hace una tarea: capturas de toda la pantalla y el texto de la orden, a MiniMax.
La voz no sale: Hex la transcribe aquí.

## Pruebas

`pruebas/probar.cmd`. No mueven el ratón, no graban y no usan internet.
