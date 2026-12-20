"""Generate the example dashboard: python tools/build_dashboard.py alice yaml > examples/dashboard-musica.yaml"""

import json
import sys

import yaml


def md_top(entity, title, with_artist):
    head = (
        "| | # | "
        + (
            "Canción | Artista"
            if with_artist == "track"
            else "Álbum | Artista"
            if with_artist == "album"
            else "Artista"
        )
        + " | Rep. | Min |"
    )
    sep = "|---|---|---|" + ("---|" if with_artist else "") + "---:|---:|"
    row = (
        '| {% if i.image %}<img src="{{ i.image }}" width="36">{% endif %} | {{ loop.index }} | {{ i.name }} | '
        + ("{{ i.artist }} | " if with_artist else "")
        + "{{ i.plays }} | {{ i.minutes }} |"
    )
    content = (
        "{%- set top = state_attr('" + entity + "', 'top_5') or [] -%}\n"
        "{%- if top %}\n" + head + "\n" + sep + "\n{%- for i in top %}\n" + row + "\n{%- endfor %}\n"
        "{%- else %}\n_Sin escuchas en este rango._\n{%- endif %}"
    )
    return {"type": "markdown", "title": title, "content": content}


def hourly(entity, title):
    return {
        "type": "custom:apexcharts-card",
        "header": {"show": True, "title": title, "show_states": False},
        "graph_span": "24h",
        "span": {"start": "day", "offset": "-30min"},
        "update_interval": "5min",
        "series": [
            {
                "entity": entity,
                "type": "column",
                "name": "Escuchas",
                "color": "#03a9f4",
                "data_generator": "const day0 = new Date(); day0.setHours(0, 0, 0, 0);\nreturn (entity.attributes.hourly_plays || []).map((v, h) => [day0.getTime() + h * 3600000, v]);",
            }
        ],
        "apex_config": {
            "xaxis": {"labels": {"format": "HH"}},
            "yaxis": {"min": 0, "forceNiceScale": True},
            "tooltip": {"x": {"format": "HH:00"}},
            "legend": {"show": False},
        },
        "grid_options": {"columns": "full", "rows": 5},
    }


def weekly(entity, title):
    return {
        "type": "custom:apexcharts-card",
        "header": {"show": True, "title": title, "show_states": False},
        "graph_span": "7d",
        "span": {"start": "isoWeek", "offset": "-12h"},
        "update_interval": "5min",
        "series": [
            {
                "entity": entity,
                "type": "column",
                "name": "Escuchas",
                "color": "#ff9800",
                "data_generator": "const d = new Date(); const monday = new Date(d.getFullYear(), d.getMonth(), d.getDate() - ((d.getDay() + 6) % 7));\nreturn (entity.attributes.weekday_plays || []).map((v, i) => [monday.getTime() + i * 86400000, v]);",
            }
        ],
        "apex_config": {
            "xaxis": {"labels": {"format": "ddd"}, "tickAmount": 7},
            "yaxis": {"min": 0, "forceNiceScale": True},
            "tooltip": {"x": {"format": "dddd"}},
            "legend": {"show": False},
        },
        "grid_options": {"columns": "full", "rows": 5},
    }


def view(u, title):
    def s(k):
        return f"sensor.spindle_{u}_{k}"

    def summary(r, label):
        return {
            "type": "grid",
            "cards": [
                {"type": "heading", "heading": label, "icon": "mdi:calendar-range"},
                *[
                    {"type": "tile", "entity": s(f"{k}_{r}"), "name": n, "icon": i, "grid_options": {"columns": 6}}
                    for k, n, i in (
                        ("reproducciones", "Reproducciones", "mdi:play-circle-outline"),
                        ("tiempo_escuchado", "Tiempo", "mdi:timer-music-outline"),
                        ("artistas_distintos", "Artistas", "mdi:account-music-outline"),
                        ("albumes_distintos", "Álbumes", "mdi:album"),
                    )
                ],
                {
                    "type": "tile",
                    "entity": s(f"hora_punta_{r}"),
                    "name": "Hora punta",
                    "icon": "mdi:clock-time-five-outline",
                    "grid_options": {"columns": 6},
                },
                *(
                    [
                        {
                            "type": "tile",
                            "entity": s("sesiones_7d"),
                            "name": "Sesiones",
                            "icon": "mdi:headphones",
                            "grid_options": {"columns": 6},
                        }
                    ]
                    if r == "7d"
                    else [
                        {
                            "type": "tile",
                            "entity": s(f"artista_mas_escuchado_{r}"),
                            "name": "Artista top",
                            "show_entity_picture": True,
                            "icon": "mdi:account-music",
                            "grid_options": {"columns": 6},
                        }
                    ]
                ),
            ],
        }

    def tops(r, label):
        return {
            "type": "grid",
            "cards": [
                {"type": "heading", "heading": label, "icon": "mdi:trophy-outline"},
                md_top(s(f"artista_mas_escuchado_{r}"), "Artistas", None),
                md_top(s(f"cancion_mas_escuchada_{r}"), "Canciones", "track"),
                md_top(s(f"album_mas_escuchado_{r}"), "Álbumes", "album"),
            ],
        }

    return {
        "title": title,
        "path": u,
        "type": "sections",
        "max_columns": 3,
        "sections": [
            {
                "type": "grid",
                "cards": [
                    {
                        "type": "heading",
                        "heading": "Ahora",
                        "icon": "mdi:music-note",
                        "badges": [
                            {
                                "type": "entity",
                                "entity": f"binary_sensor.spindle_{u}_escuchando_ahora",
                                "show_state": True,
                                "color": "green",
                                "visibility": [
                                    {
                                        "condition": "state",
                                        "entity": f"binary_sensor.spindle_{u}_escuchando_ahora",
                                        "state": "on",
                                    }
                                ],
                            }
                        ],
                    },
                    {
                        "type": "tile",
                        "entity": s("ultima_cancion"),
                        "name": "Última canción",
                        "icon": "mdi:music",
                        "vertical": False,
                        "show_entity_picture": True,
                        "grid_options": {"columns": "full"},
                    },
                    {
                        "type": "markdown",
                        "text_only": True,
                        "content": "{%- set pic = state_attr('"
                        + s("ultima_cancion")
                        + "', 'entity_picture') -%}\n"
                        + '{%- if pic %}<center><img src="{{ pic }}" width="200"></center>{% endif %}',
                    },
                    {
                        "type": "tile",
                        "entity": s("ultima_escucha"),
                        "name": "Última escucha",
                        "icon": "mdi:history",
                        "grid_options": {"columns": 6},
                    },
                    {
                        "type": "tile",
                        "entity": f"binary_sensor.spindle_{u}_escuchando_ahora",
                        "name": "Escuchando",
                        "icon": "mdi:headphones",
                        "color": "green",
                        "grid_options": {"columns": 6},
                    },
                    {
                        "type": "markdown",
                        "content": "{%- set a = state_attr('"
                        + s("ultima_cancion")
                        + "', 'album') -%}\n{%- if a %}Álbum: **{{ a }}**{% endif %}",
                        "text_only": True,
                    },
                    {
                        "type": "tile",
                        "entity": s("reproducciones_hoy"),
                        "name": "Hoy",
                        "icon": "mdi:play-circle-outline",
                        "grid_options": {"columns": 4},
                    },
                    {
                        "type": "tile",
                        "entity": s("tiempo_escuchado_hoy"),
                        "name": "Tiempo hoy",
                        "icon": "mdi:timer-outline",
                        "grid_options": {"columns": 4},
                    },
                    {
                        "type": "tile",
                        "entity": s("racha_de_escucha"),
                        "name": "Racha",
                        "icon": "mdi:fire",
                        "color": "deep-orange",
                        "grid_options": {"columns": 4},
                    },
                ],
            },
            summary("7d", "Últimos 7 días"),
            summary("30d", "Últimos 30 días"),
            tops("7d", "Más escuchado · 7 días"),
            tops("30d", "Más escuchado · 30 días"),
            {
                "type": "grid",
                "column_span": 1,
                "cards": [
                    {"type": "heading", "heading": "Cuándo escucha", "icon": "mdi:chart-bar"},
                    hourly(s("hora_punta_7d"), "Por hora · 7 días"),
                    weekly(s("hora_punta_30d"), "Por día de la semana · 30 días"),
                ],
            },
            {
                "type": "grid",
                "column_span": 3,
                "cards": [
                    {"type": "heading", "heading": "Evolución", "icon": "mdi:chart-line"},
                    {
                        "type": "statistics-graph",
                        "title": "Reproducciones (ventana de 7 y 30 días)",
                        "chart_type": "line",
                        "period": "day",
                        "days_to_show": 30,
                        "stat_types": ["max"],
                        "entities": [
                            {"entity": s("reproducciones_7d"), "name": "7 días"},
                            {"entity": s("reproducciones_30d"), "name": "30 días"},
                        ],
                        "grid_options": {"columns": 12, "rows": 5},
                    },
                    {
                        "type": "statistics-graph",
                        "title": "Escuchas por día",
                        "chart_type": "bar",
                        "period": "day",
                        "days_to_show": 30,
                        "stat_types": ["change"],
                        "entities": [{"entity": s("reproducciones_hoy"), "name": "Reproducciones"}],
                        "grid_options": {"columns": 12, "rows": 5},
                    },
                    {
                        "type": "statistics-graph",
                        "title": "Tiempo escuchado (ventana de 7 días)",
                        "chart_type": "bar",
                        "period": "day",
                        "days_to_show": 30,
                        "stat_types": ["max"],
                        "entities": [{"entity": s("tiempo_escuchado_7d"), "name": "7 días"}],
                        "grid_options": {"columns": 12, "rows": 5},
                    },
                ],
            },
        ],
    }


users = sys.argv[1].split(",")
cfg = {"title": "Música", "views": [view(u, u.capitalize()) for u in users]}

if len(sys.argv) > 2 and sys.argv[2] == "yaml":
    print(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False, width=120))
else:
    print(json.dumps(cfg, ensure_ascii=False))
