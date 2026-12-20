# Spindle for Home Assistant

[Español](#español) · [English](#english)

## Español

### Instalación y configuración

**Con HACS (recomendado).** En HACS, abre el menú de tres puntos → **Repositorios personalizados**. Añade `https://github.com/Danieldiazi/ha-spindle` con el tipo **Integración**, busca **Spindle** y descarga la versión publicada. Continúa en el paso 2.

**Instalación manual con la release.** Descarga `spindle.zip` desde [Releases](https://github.com/Danieldiazi/ha-spindle/releases/latest) y extrae su contenido en `custom_components/spindle/`. Continúa en el paso 2.

1. Como alternativa, desde la página del repositorio, selecciona **Code → Download ZIP** o clona el proyecto. Copia la carpeta `custom_components/spindle` al directorio de configuración de Home Assistant, conservando la ruta `custom_components/spindle/manifest.json`.
2. Reinicia Home Assistant. Abre **Ajustes → Dispositivos y servicios → Añadir integración → Spindle**.
3. Introduce `http://<HOST-SPINDLE>:3590` sustituyendo el marcador por el host accesible desde HA. Deja vacío el token para acceso anónimo. Si el servidor ya exige autenticación, introduce el token de lectura durante el alta. La edición posterior del token llegará en la fase 2. Si el servidor rechaza las credenciales, las entidades dejan de estar disponibles.
4. Elige el usuario por defecto, varias cuentas concretas o todos los usuarios actuales y futuros. El primer modo guarda la cuenta autorizada durante el alta. El modo «Todos» incorpora cuentas nuevas en el siguiente sondeo. HA registra en su historial qué escucha cada usuario elegido y cuándo.

### Sensores y comprobación

Cada usuario tiene **10 sensores activos y 2 desactivados**. Para cada rango (`7d` y `30d`) se muestran reproducciones, tiempo escuchado, artistas distintos y álbumes distintos. «Canciones distintas» es un sensor adicional por rango que puedes habilitar en la página del dispositivo. «Última canción» muestra artista y título con los atributos `track_id`, `title`, `artist`, `album` y `played_at`. «Última escucha» es una marca de tiempo UTC que Home Assistant presenta en la hora local.

La duración se recibe en segundos y se muestra por defecto en horas con un decimal. Los totales móviles usan `measurement` para conservar mínimos, máximos y medias del valor de la ventana. Una media semanal de 42 significa que el contador de siete días marcó 42 de media durante el intervalo del gráfico. Para saber cuántas escuchas hubo un día concreto se necesitan datos diarios.

**Idioma y estadísticas.** Los sensores de recuento usan unidades traducidas según el idioma general configurado en Home Assistant. Cambiar solo el idioma de tu perfil no modifica esas unidades. Si cambias el idioma general, una unidad como `reproducciones` puede pasar a `plays` y Home Assistant puede avisar de un cambio de unidad en las estadísticas a largo plazo. Revisa el sensor en **Herramientas para desarrolladores → Estadísticas**. Si únicamente ha cambiado el texto de la unidad, los valores numéricos representan el mismo recuento.

Compara los valores con los de Spindle para el mismo usuario y rango. Reproduce una canción y espera al siguiente sondeo (cada cinco minutos). Una cuenta sin escuchas tendrá ambos sensores de última escucha sin valor. Si desaparece una cuenta, sus entidades pasarán a no disponibles.

### Pruebas

En Linux con una versión de Python compatible con el Home Assistant que quieras probar, crea un entorno virtual, instala `pytest-homeassistant-custom-component` y ejecuta `python -m pytest` en la raíz del proyecto. Las pruebas utilizan datos ficticios.

## English

### Installation and configuration

**With HACS (recommended).** In HACS, open the three-dot menu → **Custom repositories**. Add `https://github.com/Danieldiazi/ha-spindle` as type **Integration**, find **Spindle**, and download the published version. Continue at step 2.

**Manual release installation.** Download `spindle.zip` from [Releases](https://github.com/Danieldiazi/ha-spindle/releases/latest) and extract it into `custom_components/spindle/`. Continue at step 2.

1. Alternatively, on the repository page, select **Code → Download ZIP** or clone the project. Copy `custom_components/spindle` into the Home Assistant configuration directory, preserving the path `custom_components/spindle/manifest.json`.
2. Restart Home Assistant. Open **Settings → Devices & services → Add integration → Spindle**.
3. Enter `http://<HOST-SPINDLE>:3590` with a hostname reachable from HA. Leave the token blank for anonymous access. If the server already requires authentication, enter the read token during setup. Updating the token after setup is planned for phase 2. Rejected credentials make entities unavailable.
4. Choose the default user, specific accounts, or all current and future users. The first mode remembers the account authorized at setup. All-users mode adds new accounts on the next poll. HA records what each selected user listens to and when.

### Sensors and verification

Each user has **10 enabled and 2 disabled sensors**. Each period (`7d` and `30d`) shows plays, listening time, distinct artists and distinct albums. An additional distinct-tracks sensor per period can be enabled on the device page. Last track shows the artist and title and exposes `track_id`, `title`, `artist`, `album` and `played_at`. Last listen is a UTC timestamp displayed in local time by Home Assistant.

Duration arrives in seconds and displays in hours with one decimal place by default. Rolling totals use `measurement` to retain the minimum, maximum and mean of the window value. A mean of 42 for the seven-day plays sensor means the seven-day counter averaged 42 during the chart interval. Counting plays on a specific day requires daily data.

**Language and statistics.** Count sensors use units translated into the configured Home Assistant system language. Changing only your profile language leaves those units unchanged. If you change the system language, a unit such as `plays` may become `reproducciones` and Home Assistant may report a unit change for long-term statistics. Review the sensor under **Developer tools → Statistics**. When only the unit label has changed, the numbers still represent the same count.

Compare values against Spindle for the same user and period. Play a track and wait for the next five-minute poll. Both last-listen sensors are unknown for accounts without any plays. When an account disappears, its entities become unavailable.

### Tests

On Linux with a Python version supported by the Home Assistant release under test, create a virtual environment, install `pytest-homeassistant-custom-component` and run `python -m pytest` from the repository root. Tests use synthetic data.
