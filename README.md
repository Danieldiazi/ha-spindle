# Spindle for Home Assistant

[Español](#español) · [English](#english)

## Español

[Spindle](https://github.com/xmorose/spindle) es un proyecto independiente de [xmorose](https://github.com/xmorose) que genera estadísticas de escucha para tu propio servidor [Navidrome](https://www.navidrome.org/). Es algo parecido a Last.fm o al Spotify Wrapped, pero autoalojado: registra lo que escuchas en su propia base de datos y lo muestra en una web con tus artistas, álbumes y canciones más escuchados, a qué horas escuchas, tus sesiones y un resumen del año.

**ha-spindle** lleva esas estadísticas a Home Assistant, en modo de solo lectura y solo para los usuarios que elijas. Necesitas tener Spindle ya instalado y funcionando. Esta integración no es un proyecto oficial de Spindle ni de Navidrome.

**Para qué sirve:**

- Un panel de música en casa: qué suena, lo más escuchado de la semana y del mes, a qué horas escuchas.
- Automatizaciones: encender una luz ambiente cuando empieza una sesión, avisar al llegar a una racha de días o registrar cada canción nueva con el evento `spindle_new_play`.
- Historial a largo plazo: escuchas diarias y tiempo escuchado en las estadísticas de Home Assistant, y las sesiones en el calendario.

### Capturas

Datos ficticios generados con [`tools/demo_spindle.py`](tools/demo_spindle.py), un servidor Spindle de prueba con usuarios, artistas, canciones y carátulas inventados.

![Dashboard de ejemplo con la portada de la última canción, resúmenes de 7 y 30 días, top 5 con miniaturas, gráficos por hora y por día de la semana y evolución](docs/images/dashboard.png)

| Alta: elección de usuarios | Sensores de un usuario |
|---|---|
| ![Paso «Elegir usuarios» del alta, con el aviso de que el historial de cada usuario elegido se guarda en Home Assistant](docs/images/setup.png) | ![Lista de sensores del dispositivo de un usuario](docs/images/sensors.png) |

![Calendario de Home Assistant con las sesiones de escucha de dos usuarios en diciembre](docs/images/calendar.png)

### Requisitos

| Para | Necesitas |
|---|---|
| La integración | Home Assistant **2026.2 o superior** (probada con 2026.2 y 2026.12; el icono propio se ve desde 2026.3). Un servidor [Spindle](https://github.com/xmorose/spindle) accesible desde Home Assistant y, si su web tiene contraseña, un `SPINDLE_READ_TOKEN`. No necesita ninguna tarjeta ni dependencia adicional. |
| El dashboard de ejemplo | ha-spindle **0.6.0 o superior** (por las carátulas, «hoy» y la racha) y la tarjeta [apexcharts-card](https://github.com/RomRider/apexcharts-card) (HACS / Marketplace, probada con la v3.2.0) para los dos gráficos de barras. El resto son tarjetas nativas; **no hace falta Mushroom**. |

### Instalación y configuración

1. Instala la integración por uno de estos métodos:
   - **Con HACS (recomendado).** Abre HACS (o Marketplace), busca **Spindle** y descarga la versión publicada de la integración. Spindle está en el catálogo predeterminado de HACS; no es necesario añadir un repositorio personalizado.
   - **Instalación manual con la release.** Descarga `spindle.zip` desde [Releases](https://github.com/Danieldiazi/ha-spindle/releases/latest) y extrae su contenido en `custom_components/spindle/`, dentro del directorio de configuración de Home Assistant.
   - **Desde el código fuente.** Desde la página del repositorio, selecciona **Code → Download ZIP** o clona el proyecto. Copia la carpeta `custom_components/spindle` al directorio de configuración de Home Assistant, conservando la ruta `custom_components/spindle/manifest.json`.
2. Reinicia Home Assistant. Abre **Ajustes → Dispositivos y servicios → Añadir integración → Spindle**.
3. Introduce `http://<HOST-SPINDLE>:3590` sustituyendo el marcador por el host accesible desde HA. Deja vacío el token para acceso anónimo. Si el servidor ya exige autenticación, introduce el token de lectura durante el alta. Si más adelante el servidor rechaza el token (porque lo has cambiado o activado), Home Assistant mostrará un aviso de **reautenticación** en Ajustes → Dispositivos y servicios: introduce el nuevo valor de `SPINDLE_READ_TOKEN` (o déjalo vacío si el servidor ya no pide autenticación) y la integración se recargará sola, sin perder entidades ni historial.
4. Elige el usuario por defecto, varias cuentas concretas o todos los usuarios actuales y futuros. El primer modo guarda la cuenta autorizada durante el alta. El modo «Todos» incorpora cuentas nuevas en el siguiente sondeo. HA registra en su historial qué escucha cada usuario elegido y cuándo.

### Token de lectura de Spindle

Si la web de Spindle tiene contraseña (`SPINDLE_PASSWORD_HASH`), toda su API exige sesión o token, aunque en tu navegador parezca abierta (porque ya tienes la sesión iniciada). Home Assistant necesita entonces un token de lectura:

1. Genera uno de al menos 24 caracteres: `openssl rand -hex 32`.
2. Añádelo al `docker-compose.yml` de Spindle (o a su `.env`):
   ```yaml
   environment:
     SPINDLE_READ_TOKEN: "<TOKEN-GENERADO>"
   ```
3. Recrea el contenedor (`docker compose up -d`; un `restart` no lee variables nuevas).
4. Pega el token en el alta de la integración, o en el aviso de reautenticación si ya estaba configurada.

El token da acceso de lectura a las estadísticas de todos los usuarios: trátalo como una contraseña. Home Assistant nunca lo muestra en estados, registros ni diagnósticos.

### Cambiar la URL del servidor

Si Spindle cambia de dirección, en **Ajustes → Dispositivos y servicios → Spindle → ⋮ → Reconfigurar** introduce la nueva URL. Se conservan dispositivos, entidades, opciones e historial. Deja el token vacío para mantener el actual.

### Opciones

En **Ajustes → Dispositivos y servicios → Spindle → Configurar** puedes cambiar:

- **Selección de usuarios:** solo el usuario por defecto, usuarios concretos o todos los actuales y futuros. Solo se consulta a los usuarios elegidos. Si quitas un usuario, se borran su dispositivo, sus entidades y su historial en Home Assistant. Si mantienes el modo «solo el usuario por defecto», se conserva la cuenta autorizada aunque Spindle cambie su usuario por defecto. Si aparece un usuario nuevo en Spindle y no está autorizado, verás un aviso en **Ajustes → Reparaciones**: puedes activarlo desde ahí o ignorarlo (no vuelve a salir para ese usuario). Hasta entonces no se consulta.
- **Rangos:** últimos 7, 30 o 90 días, últimos 365 días (año móvil, no natural) y desde siempre. Cada rango crea sus sensores; los de «desde siempre» usan `total_increasing`. Si quitas un rango, se borran sus entidades.
- **Intervalo de sondeo:** 5 minutos por defecto, mínimo 1.
- **Umbral de «Escuchando ahora»:** 10 minutos por defecto; lo usa el sensor «Escuchando ahora».

Al guardar, la integración se recarga sola.

### Sensores y comprobación

Con los rangos por defecto, cada usuario tiene **22 sensores activos y 2 desactivados**, además del sensor binario «Escuchando ahora», la entidad de evento «Nueva escucha» y el calendario «Sesiones de escucha». Para cada rango activado (por defecto `7d` y `30d`) se muestran reproducciones, tiempo escuchado, artistas distintos, álbumes distintos el artista, la canción y el álbum más escuchados, y la hora punta. «Canciones distintas» es un sensor adicional por rango que puedes habilitar en la página del dispositivo. «Última canción» muestra artista y título con los atributos `track_id`, `title`, `artist`, `album` y `played_at`. «Última escucha» es una marca de tiempo UTC que Home Assistant presenta en la hora local.

La duración se recibe en segundos y se muestra por defecto en horas con un decimal. Los totales móviles usan `measurement` para conservar mínimos, máximos y medias del valor de la ventana. Una media semanal de 42 significa que el contador de siete días marcó 42 de media durante el intervalo del gráfico. Para saber cuántas escuchas hubo un día concreto, usa «Reproducciones (hoy)» (ver abajo).

**Idioma y estadísticas.** Los sensores de recuento usan unidades traducidas según el idioma general configurado en Home Assistant. Cambiar solo el idioma de tu perfil no modifica esas unidades. Si cambias el idioma general, una unidad como `reproducciones` puede pasar a `plays` y Home Assistant puede avisar de un cambio de unidad en las estadísticas a largo plazo. Revisa el sensor en **Herramientas para desarrolladores → Estadísticas**. Si únicamente ha cambiado el texto de la unidad, los valores numéricos representan el mismo recuento.

#### Atributos de los sensores «más escuchado»

Estos nombres son estables y pensados para tarjetas como ApexCharts o Mushroom:

| Atributo | Contenido |
|---|---|
| `plays` | Reproducciones del primero de la lista. |
| `minutes` | Minutos escuchados del primero, con un decimal. |
| `artist` | Artista del primero (solo en canción y álbum). |
| `top_5` | Lista de hasta 5 objetos `{"name", "artist", "plays", "minutes", "image"}`, del más al menos escuchado. `artist` es `null` en el top de artistas. `image` es la URL de la carátula servida por Home Assistant, o `null` si no hay. |

El artista más escuchado cuenta cada artista por separado: una canción «A feat. B» suma para A y para B. `top_5` no se guarda en el historial para no llenar la base de datos. Si el rango no tiene escuchas, el sensor queda sin valor y `top_5` es una lista vacía.

#### Carátulas

«Última canción» y los sensores «más escuchado» muestran la carátula como imagen de la entidad, y cada elemento de `top_5` lleva su `image`. Home Assistant descarga la imagen de Spindle con el token de lectura y la sirve él mismo, así que el token nunca llega al navegador y las carátulas se ven también fuera de casa. La URL lleva una clave aleatoria que cambia al recargar la integración, y solo se sirven las carátulas de los datos actuales de los usuarios elegidos.

#### Hora punta

«Hora punta» muestra la hora local con más escuchas del rango (por ejemplo `18:00`; en caso de empate, la más temprana). Atributos estables, que no se guardan en el historial:

| Atributo | Contenido |
|---|---|
| `hourly_plays` | 24 enteros; el índice 0 son las 00:00 en la hora local de Home Assistant. Listo para un gráfico de barras de ApexCharts con `data_generator`. |
| `weekday_plays` | 7 enteros, de lunes a domingo. |
| `weekday_hourly_plays` | 7 listas de 24 enteros: escuchas por día de la semana (de lunes a domingo) y hora local. Sirve para dibujar un mapa de calor día × hora. |

Spindle agrupa las escuchas con el desfase horario actual de Home Assistant. Si el rango incluye un cambio de hora (marzo u octubre), las escuchas anteriores al cambio quedan desplazadas una hora.

#### Sesiones (7d)

Número de sesiones de escucha de los últimos 7 días, tal como las calcula Spindle. Atributos: `average_minutes` (duración media) y `last_session` (`started_at`, `ended_at`, `tracks`, `minutes`), que no se guarda en el historial.

#### Hoy y racha

- **Reproducciones (hoy)** y **Tiempo escuchado (hoy)**: escuchas desde la medianoche local; vuelven a 0 cada día. Usan `total_increasing`, así que en una tarjeta de estadísticas con «Cambio» por día obtienes un gráfico de barras de escuchas diarias.
- **Racha de escucha**: días seguidos con al menos una escucha, en hora local. Mientras hoy aún no hayas escuchado nada, la racha cuenta hasta ayer y no se rompe hasta que pasa el día entero sin música. El atributo `listened_today` indica si hoy ya hay escuchas. Se calcula con el último año, así que no pasa de 365.

Los tres salen de una sola petición diaria por usuario a `/api/timeseries` de Spindle.

#### Calendario de sesiones

Cada usuario tiene un calendario de solo lectura con sus sesiones de escucha, que puedes ver en el panel **Calendario** de Home Assistant. Cada evento lleva como título los artistas más escuchados de la sesión (por ejemplo «Artista A, Artista B +2») y como descripción la lista de canciones. El calendario está encendido mientras hay una sesión en curso, con el mismo umbral que «Escuchando ahora», así que sirve también como disparador de automatizaciones. Spindle da la hora de inicio de la última canción; el final del evento suma su duración.

#### Escuchando ahora

Sensor binario por usuario. Está activado mientras la última escucha sea más reciente que el umbral de las opciones (10 minutos por defecto) y se apaga justo al cumplirse el umbral, sin esperar al siguiente sondeo. Navidrome envía el scrobble cuando ya has escuchado parte de la canción, así que puede tardar en encenderse hasta un intervalo de sondeo.

#### Nuevas escuchas: evento `spindle_new_play`

Cada escucha nueva que aparece en Spindle desde el sondeo anterior lanza el evento `spindle_new_play` en el bus de Home Assistant y activa la entidad de evento «Nueva escucha» del usuario. Datos del evento: `user`, `track_id`, `title`, `artist`, `album` y `played_at` (ISO 8601, UTC). Una canción repetida cuenta como escucha nueva cada vez.

- En el primer arranque no se lanzan eventos del historial.
- La última escucha vista se guarda por usuario, así que reiniciar Home Assistant o recargar la integración no repite eventos.
- Solo hay eventos de los usuarios elegidos.
- Se revisan las últimas 100 escuchas en cada sondeo; si entre dos sondeos hubiera más, se perderían las más antiguas y quedaría un aviso en el log.

Ejemplo de automatización:

```yaml
triggers:
  - trigger: event
    event_type: spindle_new_play
    event_data:
      user: alice
actions:
  - action: notify.notify
    data:
      message: "{{ trigger.event.data.artist }} – {{ trigger.event.data.title }}"
```

#### Diagnóstico

Hay además un dispositivo «Spindle» (el servidor) con dos entidades de diagnóstico: «Estado del servidor» (`ok` o `unreachable`, según el `/health` de Spindle) y «Última actualización correcta». La descarga de diagnósticos de la integración no incluye el token, la URL, los nombres de usuario ni ningún dato de escucha: solo ajustes, recuentos y errores.

#### Acción `spindle.get_stats`

Devuelve como respuesta el JSON de Spindle de un usuario autorizado, para usarlo en scripts y plantillas. Parámetros: `config_entry_id`, `user`, `range` (`7d` por defecto) y `type` (`totals`, `tops`, `sessions` o `heatmap`). Solo admite usuarios elegidos en las opciones; el mapa de calor va en la hora local de Home Assistant.

```yaml
action: spindle.get_stats
data:
  config_entry_id: <ID de la entrada>
  user: alice
  range: 30d
  type: totals
response_variable: stats
```

Compara los valores con los de Spindle para el mismo usuario y rango. Reproduce una canción y espera al siguiente sondeo (cada cinco minutos por defecto). Una cuenta sin escuchas tendrá ambos sensores de última escucha sin valor. Si desaparece una cuenta, sus entidades pasarán a no disponibles.

### Dashboard de ejemplo

[`examples/dashboard-musica.yaml`](examples/dashboard-musica.yaml) es un dashboard completo para un usuario (ver [Requisitos](#requisitos)) hecho con tarjetas nativas y [apexcharts-card](https://github.com/RomRider/apexcharts-card): última escucha con su portada y «Escuchando ahora», resúmenes de 7 y 30 días, top 5 de artistas, canciones y álbumes con miniaturas, escuchas por hora y por día de la semana, y evolución con estadísticas a largo plazo. Sustituye `alice` por tu usuario y pégalo en el editor de configuración en bruto de un dashboard nuevo. Los entity_id del ejemplo están en español; si tu Home Assistant creó las entidades en otro idioma, ajústalos.

### Limitaciones conocidas

- Spindle no tiene versión en su API: si cambia la forma de sus respuestas, algunos sensores pueden quedarse sin valor hasta que se adapte la integración.
- Los gráficos por hora y la racha usan el desfase horario actual; en un rango con cambio de hora, las escuchas anteriores al cambio quedan desplazadas una hora.
- No hay «escuchando ahora» en tiempo real: depende del scrobble de Navidrome y del intervalo de sondeo.
- Las unidades de los recuentos cambian con el idioma general de Home Assistant (ver «Idioma y estadísticas»).

### Eliminar la integración

1. En **Ajustes → Dispositivos y servicios → Spindle**, abre el menú de tres puntos de la entrada y elige **Eliminar**. Se borran sus dispositivos, entidades y las marcas de escuchas guardadas para los eventos.
2. Si la instalaste con HACS, elimínala también en HACS; si fue manual, borra la carpeta `custom_components/spindle` y reinicia Home Assistant.
3. Si ya no lo usas, quita `SPINDLE_READ_TOKEN` de la configuración de Spindle y recrea el contenedor.

### Problemas frecuentes

- **Spindle no aparece en «Añadir integración»:** la carpeta tiene que ser `custom_components/spindle/` con `manifest.json` directamente dentro (no `custom_components/ha-spindle-main/…`). Reinicia Home Assistant después de copiarla.
- **«El servidor ha rechazado el token de lectura»:** la web de Spindle tiene contraseña; configura `SPINDLE_READ_TOKEN` (ver arriba).
- **«No se puede conectar a Spindle»:** comprueba que la URL es accesible desde Home Assistant (no desde tu ordenador) y que el contenedor está en marcha.
- **Las estadísticas a largo plazo avisan de un cambio de unidad:** en **Herramientas para desarrolladores → Estadísticas**, pulsa «Corregir» y actualiza la unidad.
- **Una canción tarda en aparecer:** Navidrome envía el scrobble cuando has escuchado parte de la canción; después llega en el siguiente sondeo.
- **No hay carátulas:** Spindle obtiene las imágenes de Navidrome con `NAVIDROME_URL`, `NAVIDROME_USER` y `NAVIDROME_PASSWORD`. Si su web tampoco muestra portadas, revisa esas variables y recrea el contenedor.

### Pruebas

En Linux, crea un entorno virtual con Python 3.14 (3.14.2 o posterior), instala las dependencias con `python -m pip install -r requirements-test.txt` y ejecuta `python -m pytest` en la raíz del proyecto. Las pruebas utilizan datos ficticios.

## English

[Spindle](https://github.com/xmorose/spindle) is an independent project by [xmorose](https://github.com/xmorose) that builds listening statistics for your own [Navidrome](https://www.navidrome.org/) server. Think Last.fm or Spotify Wrapped, but self-hosted: it records what you play in its own database and shows your top artists, albums and tracks, when you listen, your sessions and a year in review in a web UI.

**ha-spindle** brings those statistics into Home Assistant, read-only and only for the users you choose. You need Spindle already installed and running. This integration is not an official Spindle or Navidrome project.

**Use cases:**

- A home music dashboard: what is playing, the week's and month's favourites, when you listen.
- Automations: turn on ambient lights when a session starts, celebrate a listening streak, or log each new track with the `spindle_new_play` event.
- Long-term history: daily plays and listening time in Home Assistant's statistics, and sessions in the calendar.

### Screenshots

Synthetic data generated with [`tools/demo_spindle.py`](tools/demo_spindle.py), a fake Spindle server with invented users, artists, tracks and covers. The screenshots show Home Assistant in Spanish; entity names follow your system language.

![Example dashboard with the last track's cover, 7- and 30-day summaries, top 5 with thumbnails, hourly and weekday charts and history](docs/images/dashboard.png)

| Setup: choosing users | One user's sensors |
|---|---|
| ![The "Choose users" setup step, with the notice that each selected user's history is stored in Home Assistant](docs/images/setup.png) | ![Sensor list of a user's device](docs/images/sensors.png) |

![Home Assistant calendar with two users' listening sessions in December](docs/images/calendar.png)

### Requirements

| For | You need |
|---|---|
| The integration | Home Assistant **2026.2 or later** (tested with 2026.2 and 2026.12; the bundled icon shows from 2026.3). A [Spindle](https://github.com/xmorose/spindle) server reachable from Home Assistant and, if its web UI has a password, a `SPINDLE_READ_TOKEN`. No extra cards or dependencies. |
| The example dashboard | ha-spindle **0.6.0 or later** (for cover art, "today" and the streak) and the [apexcharts-card](https://github.com/RomRider/apexcharts-card) card (HACS / Marketplace, tested with v3.2.0) for the two bar charts. Everything else is native; **Mushroom is not needed**. |

### Installation and configuration

1. Install the integration using one of these methods:
   - **With HACS (recommended).** Open HACS (or Marketplace), search for **Spindle**, and download the published version of the integration. Spindle is listed in the default HACS catalog; there is no need to add a custom repository.
   - **Manual release installation.** Download `spindle.zip` from [Releases](https://github.com/Danieldiazi/ha-spindle/releases/latest) and extract its contents into `custom_components/spindle/` within the Home Assistant configuration directory.
   - **From source.** On the repository page, select **Code → Download ZIP** or clone the project. Copy `custom_components/spindle` into the Home Assistant configuration directory, preserving the path `custom_components/spindle/manifest.json`.
2. Restart Home Assistant. Open **Settings → Devices & services → Add integration → Spindle**.
3. Enter `http://<HOST-SPINDLE>:3590` with a hostname reachable from HA. Leave the token blank for anonymous access. If the server already requires authentication, enter the read token during setup. If the server later rejects the token (because you changed or enabled it), Home Assistant shows a **reauthentication** prompt under Settings → Devices & services: enter the new `SPINDLE_READ_TOKEN` value (or leave it empty if the server no longer requires authentication) and the integration reloads without losing entities or history.
4. Choose the default user, specific accounts, or all current and future users. The first mode remembers the account authorized at setup. All-users mode adds new accounts on the next poll. HA records what each selected user listens to and when.

### Spindle read token

If Spindle's web UI has a password (`SPINDLE_PASSWORD_HASH`), its whole API requires a session or a token, even if it looks open in your browser (because you are already signed in). Home Assistant then needs a read token:

1. Generate one with at least 24 characters: `openssl rand -hex 32`.
2. Add it to Spindle's `docker-compose.yml` (or its `.env`):
   ```yaml
   environment:
     SPINDLE_READ_TOKEN: "<GENERATED-TOKEN>"
   ```
3. Recreate the container (`docker compose up -d`; `restart` does not read new variables).
4. Paste the token when adding the integration, or in the reauthentication prompt if it is already set up.

The token grants read access to every user's statistics: treat it like a password. Home Assistant never shows it in states, logs or diagnostics.

### Changing the server URL

If Spindle moves, open **Settings → Devices & services → Spindle → ⋮ → Reconfigure** and enter the new URL. Devices, entities, options and history are kept. Leave the token empty to keep the current one.

### Options

Under **Settings → Devices & services → Spindle → Configure** you can change:

- **User selection:** default user only, specific users, or all current and future users. Only the chosen users are queried. Removing a user deletes its device, entities and history in Home Assistant. Keeping "default user only" keeps the account authorised earlier even if Spindle's default user changes. When a new, unauthorised user appears in Spindle, a notice shows up under **Settings → Repairs**: enable it from there or ignore it (it will not come back for that user). Until then it is not queried.
- **Ranges:** last 7, 30 or 90 days, last 365 days (rolling, not the calendar year) and all time. Each range creates its own sensors; all-time sensors use `total_increasing`. Removing a range deletes its entities.
- **Polling interval:** 5 minutes by default, minimum 1.
- **Listening-now threshold:** 10 minutes by default; used by the "Listening now" sensor.

Saving reloads the integration.

### Sensors and verification

With the default ranges each user has **22 enabled and 2 disabled sensors**, plus the "Listening now" binary sensor, the "New play" event entity and the "Listening sessions" calendar. Each enabled period (`7d` and `30d` by default) shows plays, listening time, distinct artists, distinct albums the top artist, track and album, and the peak hour. An additional distinct-tracks sensor per period can be enabled on the device page. Last track shows the artist and title and exposes `track_id`, `title`, `artist`, `album` and `played_at`. Last listen is a UTC timestamp displayed in local time by Home Assistant.

Duration arrives in seconds and displays in hours with one decimal place by default. Rolling totals use `measurement` to retain the minimum, maximum and mean of the window value. A mean of 42 for the seven-day plays sensor means the seven-day counter averaged 42 during the chart interval. Counting plays on a specific day requires daily data.

**Language and statistics.** Count sensors use units translated into the configured Home Assistant system language. Changing only your profile language leaves those units unchanged. If you change the system language, a unit such as `plays` may become `reproducciones` and Home Assistant may report a unit change for long-term statistics. Review the sensor under **Developer tools → Statistics**. When only the unit label has changed, the numbers still represent the same count.

#### Top sensor attributes

These names are stable and meant for cards such as ApexCharts or Mushroom:

| Attribute | Content |
|---|---|
| `plays` | Plays of the first item. |
| `minutes` | Minutes listened to the first item, one decimal. |
| `artist` | Artist of the first item (track and album only). |
| `top_5` | List of up to 5 objects `{"name", "artist", "plays", "minutes", "image"}`, most played first. `artist` is `null` for the artist top. `image` is the cover URL served by Home Assistant, or `null` if there is none. |

The top artist counts each artist individually: a track by "A feat. B" counts for both A and B. `top_5` is not recorded in history to keep the database small. A range without plays leaves the sensor unknown with an empty `top_5`.

#### Cover art

"Last track" and the top sensors show the cover as their entity picture, and every `top_5` item has its `image`. Home Assistant downloads the image from Spindle with the read token and serves it itself, so the token never reaches the browser and covers also work away from home. The URL carries a random key that changes when the integration reloads, and only covers present in the current data of the selected users are served.

#### Peak hour

"Peak hour" shows the local hour with most plays in the range (for example `18:00`; ties go to the earliest hour). Stable attributes, not recorded in history:

| Attribute | Content |
|---|---|
| `hourly_plays` | 24 integers; index 0 is 00:00 in Home Assistant's local time. Ready for an ApexCharts bar chart with `data_generator`. |
| `weekday_plays` | 7 integers, Monday to Sunday. |
| `weekday_hourly_plays` | 7 lists of 24 integers: plays per weekday (Monday to Sunday) and local hour, for a day × hour heatmap. |

Spindle groups plays using Home Assistant's current UTC offset. If the range spans a daylight-saving change (March or October), plays before the change are shifted by one hour.

#### Sessions (7d)

Number of listening sessions in the last 7 days, as computed by Spindle. Attributes: `average_minutes` (mean duration) and `last_session` (`started_at`, `ended_at`, `tracks`, `minutes`), which is not recorded in history.

#### Today and streak

- **Plays (today)** and **Listening time (today)**: plays since local midnight; they return to 0 every day. They use `total_increasing`, so a statistics card showing the daily "Change" gives a bar chart of daily plays.
- **Listening streak**: consecutive local days with at least one play. While today has no plays yet, the streak counts up to yesterday and only breaks after a whole day without music. The `listened_today` attribute says whether today already has plays. It is computed from the last year, so it stops at 365.

All three come from a single daily request per user to Spindle's `/api/timeseries`.

#### Sessions calendar

Each user has a read-only calendar of listening sessions, shown in Home Assistant's **Calendar** panel. Each event is titled with the session's most played artists (for example "Artist A, Artist B +2") and lists its tracks in the description. The calendar is on while a session is in progress, with the same threshold as "Listening now", so it can also trigger automations. Spindle reports when the last track started; the event's end adds its duration.

#### Listening now

Binary sensor per user. It is on while the last play is more recent than the threshold in the options (10 minutes by default) and turns off exactly when the threshold expires, without waiting for the next poll. Navidrome sends the scrobble after part of the track has played, so turning on can take up to one polling interval.

#### New plays: `spindle_new_play` event

Every play that appears in Spindle since the previous poll fires `spindle_new_play` on Home Assistant's event bus and triggers the user's "New play" event entity. Event data: `user`, `track_id`, `title`, `artist`, `album` and `played_at` (ISO 8601, UTC). A repeated track counts as a new play each time.

- No events are fired for existing history on the first start.
- The last play seen is stored per user, so restarting Home Assistant or reloading the integration does not repeat events.
- Events are only fired for the selected users.
- The last 100 plays are checked on every poll; if there were more between two polls, the oldest would be skipped and a warning logged.

Example automation:

```yaml
triggers:
  - trigger: event
    event_type: spindle_new_play
    event_data:
      user: alice
actions:
  - action: notify.notify
    data:
      message: "{{ trigger.event.data.artist }} – {{ trigger.event.data.title }}"
```

#### Diagnostics

A "Spindle" device (the server) has two diagnostic entities: "Server status" (`ok` or `unreachable`, from Spindle's `/health`) and "Last successful update". The integration's diagnostics download contains no token, URL, usernames or listening data: only settings, counts and errors.

#### `spindle.get_stats` action

Returns Spindle's JSON for an authorised user as a response, for scripts and templates. Fields: `config_entry_id`, `user`, `range` (default `7d`) and `type` (`totals`, `tops`, `sessions` or `heatmap`). Only users selected in the options are accepted; heatmap hours are in Home Assistant's local time.

```yaml
action: spindle.get_stats
data:
  config_entry_id: <entry ID>
  user: alice
  range: 30d
  type: totals
response_variable: stats
```

Compare values against Spindle for the same user and period. Play a track and wait for the next poll (five minutes by default). Both last-listen sensors are unknown for accounts without any plays. When an account disappears, its entities become unavailable.

### Example dashboard

[`examples/dashboard-musica.yaml`](examples/dashboard-musica.yaml) is a complete dashboard for one user (see [Requirements](#requirements)) built with native cards and [apexcharts-card](https://github.com/RomRider/apexcharts-card): last play with its cover and "Listening now", 7- and 30-day summaries, top 5 artists, tracks and albums with thumbnails, plays per hour and per weekday, and long-term trends. Replace `alice` with your username and paste it into the raw configuration editor of a new dashboard. The example's entity IDs are Spanish; adjust them if Home Assistant created the entities in another language.

### Known limitations

- Spindle's API is not versioned: if its responses change, some sensors may stay empty until the integration is updated.
- Hourly charts and the streak use the current UTC offset; in a range spanning a daylight-saving change, plays before the change are shifted by one hour.
- There is no real-time "now playing": it depends on Navidrome's scrobble and the polling interval.
- Count units follow Home Assistant's system language (see "Language and statistics").

### Removing the integration

1. In **Settings → Devices & services → Spindle**, open the entry's three-dot menu and select **Delete**. Its devices, entities and the stored new-play markers are removed.
2. If you installed it with HACS, remove it in HACS too; if manually, delete `custom_components/spindle` and restart Home Assistant.
3. If you no longer need it, remove `SPINDLE_READ_TOKEN` from Spindle's configuration and recreate the container.

### Troubleshooting

- **Spindle is not listed under "Add integration":** the folder must be `custom_components/spindle/` with `manifest.json` directly inside (not `custom_components/ha-spindle-main/…`). Restart Home Assistant after copying it.
- **"The server rejected the read token":** Spindle's web UI has a password; set `SPINDLE_READ_TOKEN` (see above).
- **"Cannot connect to Spindle":** check that the URL is reachable from Home Assistant (not just from your computer) and that the container is running.
- **Long-term statistics report a unit change:** in **Developer tools → Statistics**, select "Fix" and update the unit.
- **A track takes a while to appear:** Navidrome scrobbles after part of the track has played; it then arrives with the next poll.
- **No cover art:** Spindle fetches images from Navidrome using `NAVIDROME_URL`, `NAVIDROME_USER` and `NAVIDROME_PASSWORD`. If Spindle's web UI shows no covers either, check those variables and recreate the container.

### Tests

On Linux, create a virtual environment with Python 3.14 (3.14.2 or newer), install the dependencies with `python -m pip install -r requirements-test.txt`, and run `python -m pytest` from the repository root. Tests use synthetic data.
