"""Constantes de l'intégration BoulderBar."""
from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "boulderbar"

API_URL: Final = "https://boulderbar.net/wp-json/boulderbar/v1/capacity"
SCAN_INTERVAL: Final = timedelta(minutes=5)

# id API -> nom affiché
LOCATIONS: Final[dict[str, str]] = {
    "260": "Linz",
    "261": "Salzburg",
    "262": "Hannovergasse",
    "263": "Hauptbahnhof",
    "264": "Seestadt",
    "265": "Wienerberg",
    "284": "St. Pölten",
}

# Clés de configuration / options
CONF_LOCATIONS: Final = "locations"
CONF_PERSON: Final = "person"
CONF_ZONES: Final = "zones"
CONF_NOTIFY: Final = "notify_service"
CONF_REDUCED_UNTIL: Final = "reduced_until_hour"
CONF_ONE_PER_DAY: Final = "one_visit_per_day"
CONF_EXPIRY_MESSAGE: Final = "expiry_message"

DEFAULT_REDUCED_UNTIL: Final = 14
DEFAULT_ONE_PER_DAY: Final = True
DEFAULT_EXPIRY_MESSAGE: Final = "Mist ! Dein Kletterabo ist abgelaufen !"

# Tarifs par défaut (modifiables via les entités number)
DEFAULT_PRICE_REDUCED: Final = 11.90
DEFAULT_PRICE_NORMAL: Final = 13.90

# Stockage persistant de la carte
STORAGE_VERSION: Final = 1
STORAGE_KEY: Final = f"{DOMAIN}.kletterkarte"

# Évènements émis sur le bus
EVENT_VISIT: Final = f"{DOMAIN}_visit"
EVENT_EXPIRED: Final = f"{DOMAIN}_card_expired"
