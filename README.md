# Spindle for Home Assistant · 0.1.0

## Prueba de la fase 1

1. Descomprime el ZIP y copia la carpeta `custom_components/spindle` dentro del directorio de configuración de Home Assistant, conservando la ruta `custom_components/spindle/manifest.json`.
2. Reinicia Home Assistant. En Ajustes → Dispositivos y servicios → Añadir integración, busca Spindle.
3. Introduce `http://<HOST-SPINDLE>:3590`, sustituyendo el marcador por el host accesible desde HA. Deja vacío el token si tu servidor permite lecturas anónimas.
4. Selecciona «Solo el usuario por defecto» para una primera prueba. También puedes seleccionar varias cuentas o autorizar a todas las actuales y futuras.
5. Comprueba que hay un dispositivo por usuario elegido y nueve sensores por dispositivo. Compara los totales de siete y treinta días con la web de Spindle. Reproduce una canción y espera al siguiente sondeo (cinco minutos). Abre los atributos de «Última canción» y comprueba el identificador de pista y la hora UTC.
6. Si una cuenta nunca ha escuchado música, «Última canción» aparecerá sin valor. Un fallo de conexión con un recurso deja sus sensores no disponibles. Una cuenta retirada del servidor deja de consultarse.

Los rangos muestran reproducciones, duración, artistas y álbumes distintos. La duración usa segundos nativos y sugiere horas con un decimal. Los agregados de ventanas móviles conservan el historial normal de estados. Un total semanal no permite reconstruir la escucha de cada día.

La selección por defecto conserva la cuenta autorizada durante el alta. Un cambio posterior del usuario por defecto del servidor no habilita otra cuenta sin consentimiento. En modo «Todos», las nuevas cuentas aparecen durante el siguiente sondeo. Las opciones de edición, reautenticación y los eventos corresponden a la siguiente fase.

## Phase 1 installation

Copy `custom_components/spindle` to the Home Assistant configuration directory and restart. Add Spindle under Settings → Devices & services. Enter `http://<HOST-SPINDLE>:3590` with the actual hostname and optionally a read token. Choose the default user, selected users or all current and future users. Expect four sensors per period (7d and 30d) and one last-track sensor per user. Polling interval is five minutes.

## Developer tests

Use a Linux environment and a Python version supported by the Home Assistant release under test. Install `pytest-homeassistant-custom-component` in a fresh virtual environment, then run `python -m pytest` from the directory containing this file. Test data are synthetic.
