"""Constants for Spindle."""

DOMAIN = "spindle"

CONF_MODE = "mode"
CONF_ACCOUNTS = "accounts"
CONF_RANGES = "ranges"
CONF_INTERVAL = "interval"
CONF_THRESHOLD = "listening_threshold"

MODE_DEFAULT = "default"
MODE_SELECTED = "selected"
MODE_ALL = "all"
MODES = (MODE_DEFAULT, MODE_SELECTED, MODE_ALL)

# Order matters: entities are created in this order.
ALL_RANGES = ("7d", "30d", "90d", "year", "all")
DEFAULT_RANGES = ("7d", "30d")
# Shown in entity names; "all" has its own translation keys instead.
RANGE_LABELS = {"7d": "7d", "30d": "30d", "90d": "90d", "year": "365d"}

DEFAULT_INTERVAL = 5
MIN_INTERVAL = 1
MAX_INTERVAL = 1440
DEFAULT_THRESHOLD = 10
MIN_THRESHOLD = 1
MAX_THRESHOLD = 240
