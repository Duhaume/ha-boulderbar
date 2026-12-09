"""Constantes de l'intégration BoulderBar."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Final

DOMAIN: Final = "boulderbar"

API_URL: Final = "https://boulderbar.net/wp-json/boulderbar/v1/capacity"
SCAN_INTERVAL: Final = timedelta(minutes=5)

REGION_WIEN: Final = "wien"  # Wien & St. Pölten
REGION_WEST: Final = "west"  # Salzburg & Linz


@dataclass(frozen=True)
class Gym:
    name: str
    region: str
    latitude: float
    longitude: float


# id API -> salle. Coordonnées approximatives (modifiables dans les options).
GYMS: Final[dict[str, Gym]] = {
    "262": Gym("Hannovergasse", REGION_WIEN, 48.23139, 16.36778),
    "263": Gym("Hauptbahnhof", REGION_WIEN, 48.18380, 16.38010),
    "264": Gym("Seestadt", REGION_WIEN, 48.22650, 16.50850),
    "265": Gym("Wienerberg", REGION_WIEN, 48.17050, 16.33850),
    "284": Gym("St. Pölten", REGION_WIEN, 48.21600, 15.62900),
    "260": Gym("Linz", REGION_WEST, 48.27000, 14.25600),
    "261": Gym("Salzburg", REGION_WEST, 47.81500, 13.05700),
}

CATEGORIES: Final = ("adult", "student", "youth", "child")
DURATIONS: Final = ("none", "1", "3", "6", "12", "ticket", "custom")
# Nombre de mois par durée d'abonnement
DURATION_MONTHS: Final = {"1": 1, "3": 3, "6": 6, "12": 12, "ticket": 12}

# Grille officielle boulderbar.net/preise (en vigueur depuis le 1.8.2026)
PRICES_AS_OF: Final = "08/2026"
SINGLE_PRICES: Final[dict[str, dict[str, tuple[float, float]]]] = {
    # catégorie: (normal, happy hour)
    REGION_WIEN: {
        "adult": (14.5, 12.3),
        "student": (13.1, 11.1),
        "youth": (11.6, 9.3),
        "child": (10.3, 8.2),
    },
    REGION_WEST: {
        "adult": (13.9, 11.7),
        "student": (12.5, 10.1),
        "youth": (11.2, 8.9),
        "child": (9.9, 7.4),
    },
}
ABO_PRICES: Final[dict[str, dict[str, dict[str, float]]]] = {
    REGION_WIEN: {
        "adult": {"1": 110, "3": 260, "6": 440, "12": 645, "ticket": 700},
        "student": {"1": 100, "3": 235, "6": 400, "12": 590, "ticket": 635},
        "youth": {"1": 70, "3": 165, "6": 280, "12": 410, "ticket": 445},
        "child": {"3": 115, "6": 195, "12": 290, "ticket": 315},
    },
    REGION_WEST: {
        "adult": {"1": 113, "3": 265, "6": 430, "12": 620, "ticket": 675},
        "student": {"1": 102, "3": 235, "6": 385, "12": 565, "ticket": 610},
        "youth": {"1": 91, "3": 170, "6": 265, "12": 395, "ticket": 430},
        "child": {"3": 125, "6": 190, "12": 280, "ticket": 305},
    },
}

# Clés d'options
CONF_LOCATIONS: Final = "locations"
CONF_REGION: Final = "region"
CONF_CATEGORY: Final = "category"
CONF_PRICE_NORMAL: Final = "price_normal"
CONF_PRICE_HAPPY: Final = "price_happy"
CONF_HAPPY_UNTIL: Final = "happy_hour_until"
CONF_WORKDAY: Final = "workday_entity"
CONF_DURATION: Final = "card_duration"
CONF_START: Final = "card_start"
CONF_CARD_PRICE: Final = "card_price"
CONF_CARD_END: Final = "card_end"
CONF_PERSON: Final = "person"
CONF_RADIUS: Final = "radius"
CONF_NOTIFY: Final = "notify_service"
CONF_NOTIFY_TIME: Final = "notify_time"
CONF_EXPIRY_MESSAGE: Final = "expiry_message"
CONF_GYM_COORDS: Final = "gym_coords"
CONF_RESET: Final = "reset_counters"
CONF_CREATE_ZONES: Final = "create_zones"
CONF_NOTIFY_VISIT: Final = "notify_visit"
CONF_VISIT_MESSAGE: Final = "visit_message"

# Notification à chaque séance comptée. Variables : {salle} {prix} {seances} {rendement} {reste}
VISIT_TITLES: Final = {"fr": "Kletterkarte · {salle}", "de": "Kletterkarte · {salle}", "en": "Kletterkarte · {salle}"}
VISIT_MESSAGES: Final = {
    "fr": "1 séance comptée · {prix} · {rendement} % de rentabilité",
    "de": "1 Besuch gezählt · {prix} · {rendement} % Rendite",
    "en": "1 visit counted · {prix} · {rendement} % return",
}

DEFAULTS: Final = {
    CONF_LOCATIONS: [],
    CONF_REGION: REGION_WIEN,
    CONF_CATEGORY: "adult",
    CONF_HAPPY_UNTIL: "15:00:00",
    CONF_DURATION: "none",
    CONF_RADIUS: 100,
    CONF_NOTIFY_VISIT: True,
    CONF_CREATE_ZONES: True,
    CONF_NOTIFY_TIME: "09:00:00",
    CONF_EXPIRY_MESSAGE: "Mist ! Dein Kletterabo ist abgelaufen !",
    CONF_GYM_COORDS: {},
}

STORAGE_VERSION: Final = 1
STORAGE_KEY: Final = f"{DOMAIN}.kletterkarte"

EVENT_VISIT: Final = f"{DOMAIN}_visit"
EVENT_EXPIRED: Final = f"{DOMAIN}_card_expired"
