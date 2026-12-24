# Hexfall (uso propio)

Un compañero flotante: le dices algo y lo hace en tu PC. Hex es su oído y Freefall sus manos.

## Usar

1. `instalar.ps1` una vez en cada PC. Después, busca **Hexfall** en Inicio y ánclalo a la barra.
2. Al abrirse ya escucha. Habla y calla: empieza solo. Para otra orden, púlsalo, mantén
   **Ctrl derecho** o pulsa su icono de la barra. Botón derecho: escribir la orden, registros, salir.
3. Se para con su botón o con Esc dos veces. Se puede arrastrar.

| Color | Qué pasa |
|---|---|
| Gris | En reposo |
| Verde azulado | Escucha |
| Ámbar | Piensa o comprueba |
| Coral | Está usando el PC |
| Violeta | Pregunta (antes de enviar, borrar, pagar, escribir claves o perder texto) |
| Verde | Terminó y lo comprobó |
| Rojo | Algo falló |

Lo que ya tenías abierto es tuyo: no escribe ahí si antes no lo ha elegido (con `open` o pulsando dentro).
Si hay un cambio nuevo en el repo, se reinicia solo con él en la siguiente orden.

## Piezas

| Archivo | Qué hace |
|---|---|
| `hexfall.py` | El programa: une la voz, el flotante y la tarea |
| `ventana.py`, `dibujo.py` | El flotante, el icono de la barra y el puntero |
| `abrir.py` | Abrir apps, carpetas y páginas, y decirle al modelo qué ventana hay delante |
| `raton.py`, `foco.py` | Pulsar sin mover el ratón y saber qué se pulsa o dónde se escribe |
| `voz.py`, `sonido.py` | Grabar con Hex, notar cuándo termina la frase y saber qué app está sonando |
| `tarea.py`, `config.toml` | Una tarea con MiniMax: permisos y verificación final |
| `nucleo/` | [Freefall](https://github.com/walidboulanouar/freefall), MIT, sin cambios |

[Hex](https://github.com/anomalyco/hex) (Anomaly, MIT) se instala aparte.

## Qué sale del PC

Mientras hace una tarea: capturas de toda la pantalla y el texto de la orden, a MiniMax. La voz no
sale; el texto de lo que dices sí, para arreglar lo mal oído. Hexfall no aparece en las capturas, tampoco en las que hagas tú. La clave de MiniMax se lee
de Pi Agent y nunca se guarda aquí.

## Pruebas

`pruebas/probar.cmd`: sin internet, sin grabar y sin mover el ratón.
