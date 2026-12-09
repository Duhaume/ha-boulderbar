"""Logique de la Kletterkarte : tarifs, abonnement, séances, présence GPS, expiration."""
from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime, time
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, HomeAssistant, State, callback
from homeassistant.helpers.event import (
    async_track_point_in_time,
    async_track_state_change_event,
    async_track_time_change,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util.location import distance

from .const import (
    ABO_PRICES,
    CONF_CARD_END,
    CONF_CARD_PRICE,
    CONF_CATEGORY,
    CONF_DURATION,
    CONF_EXPIRY_MESSAGE,
    CONF_GYM_COORDS,
    CONF_HAPPY_UNTIL,
    CONF_NOTIFY,
    CONF_NOTIFY_TIME,
    CONF_NOTIFY_VISIT,
    CONF_VISIT_MESSAGE,
    CONF_PERSON,
    CONF_PRICE_HAPPY,
    CONF_PRICE_NORMAL,
    CONF_RADIUS,
    CONF_REGION,
    CONF_START,
    CONF_WORKDAY,
    DEFAULTS,
    DURATION_MONTHS,
    EVENT_EXPIRED,
    EVENT_VISIT,
    GYMS,
    SINGLE_PRICES,
    STORAGE_KEY,
    STORAGE_VERSION,
    VISIT_MESSAGES,
    VISIT_TITLES,
)

_LOGGER = logging.getLogger(__name__)

# Tolérance max ajoutée au rayon selon la précision GPS (m)
MAX_ACCURACY_BONUS = 150
# Distance max entre le centre d'une zone HA et une salle pour l'y rattacher (m)
ZONE_MATCH_DISTANCE = 400
# États de personne qui ne sont pas des zones
NON_ZONE_STATES = {"home", "not_home", "unknown", "unavailable"}


def add_months(start: date, months: int) -> date:
    """Ajoute des mois calendaires (31/01 + 1 mois -> 28/02 ou 29/02)."""
    month_index = start.month - 1 + months
    year, month = start.year + month_index // 12, month_index % 12 + 1
    for day in (start.day, 30, 29, 28):
        try:
            return date(year, month, day)
        except ValueError:
            continue
    raise ValueError(start)


def gym_coords(options: dict[str, Any], gym_id: str) -> tuple[float, float, float]:
    """(lat, lon, rayon) d'une salle, en tenant compte des surcharges de l'UI."""
    gym = GYMS[gym_id]
    override = options.get(CONF_GYM_COORDS, {}).get(gym_id, {})
    return (
        float(override.get("latitude", gym.latitude)),
        float(override.get("longitude", gym.longitude)),
        float(override.get("radius", options.get(CONF_RADIUS, DEFAULTS[CONF_RADIUS]))),
    )


class KletterKarte:
    """Compteurs persistants + automatismes. Les tarifs viennent des options."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{STORAGE_KEY}.{entry.entry_id}"
        )
        self.accumulated: float = 0.0
        self.visits: int = 0
        self.last_visit: date | None = None
        self.current_gym: str | None = None

        self._listeners: list[CALLBACK_TYPE] = []
        self._unsubs: list[CALLBACK_TYPE] = []

    # ------------------------------------------------------------------ options
    @property
    def opt(self) -> dict[str, Any]:
        return {**DEFAULTS, **self.entry.data, **self.entry.options}

    @property
    def official_single(self) -> tuple[float, float]:
        o = self.opt
        return SINGLE_PRICES[o[CONF_REGION]][o[CONF_CATEGORY]]

    @property
    def price_normal(self) -> float:
        value = self.opt.get(CONF_PRICE_NORMAL)
        return float(value) if value not in (None, "") else self.official_single[0]

    @property
    def price_happy(self) -> float:
        value = self.opt.get(CONF_PRICE_HAPPY)
        return float(value) if value not in (None, "") else self.official_single[1]

    @property
    def happy_until(self) -> time:
        return dt_util.parse_time(self.opt[CONF_HAPPY_UNTIL]) or time(15)

    def is_happy_hour(self, now: datetime | None = None) -> bool:
        now = now or dt_util.now()
        if now.time() >= self.happy_until:
            return False
        if workday := self.opt.get(CONF_WORKDAY):
            state = self.hass.states.get(workday)
            if state is not None and state.state in ("on", "off"):
                return state.state == "on"
        return now.weekday() < 5

    def current_price(self, now: datetime | None = None) -> float:
        return self.price_happy if self.is_happy_hour(now) else self.price_normal

    # ------------------------------------------------------------------ abonnement
    @property
    def card_price(self) -> float:
        o = self.opt
        if (value := o.get(CONF_CARD_PRICE)) not in (None, ""):
            return float(value)
        return float(ABO_PRICES[o[CONF_REGION]][o[CONF_CATEGORY]].get(o[CONF_DURATION], 0))

    @property
    def card_start(self) -> date | None:
        value = self.opt.get(CONF_START)
        return dt_util.parse_date(value) if value else None

    @property
    def card_end(self) -> date | None:
        """Premier jour où la carte n'est plus valable."""
        o = self.opt
        if o[CONF_DURATION] == "none":
            return None
        if o[CONF_DURATION] == "custom" or o.get(CONF_CARD_END):
            return dt_util.parse_date(o[CONF_CARD_END]) if o.get(CONF_CARD_END) else None
        if (start := self.card_start) is None:
            return None
        return add_months(start, DURATION_MONTHS[o[CONF_DURATION]])

    @property
    def expiry(self) -> datetime | None:
        """Date/heure de la notification d'expiration (jour de fin à l'heure choisie)."""
        if (end := self.card_end) is None:
            return None
        notify_at = dt_util.parse_time(self.opt[CONF_NOTIFY_TIME]) or time(9)
        return datetime.combine(end, notify_at, tzinfo=dt_util.get_default_time_zone())

    @property
    def rendement(self) -> float:
        price = self.card_price
        return round(self.accumulated / price * 100, 1) if price > 0 else 0.0

    @property
    def remaining(self) -> float:
        return round(self.card_price - self.accumulated, 2)

    @property
    def cost_per_visit(self) -> float | None:
        return round(self.card_price / self.visits, 2) if self.visits else None

    # ------------------------------------------------------------------ stockage
    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.accumulated = float(data.get("accumulated", 0.0))
        self.visits = int(data.get("visits", 0))
        if last := data.get("last_visit"):
            self.last_visit = dt_util.parse_date(last)

    def _serialize(self) -> dict[str, Any]:
        return {
            "accumulated": self.accumulated,
            "visits": self.visits,
            "last_visit": self.last_visit.isoformat() if self.last_visit else None,
        }

    async def async_flush(self) -> None:
        await self._store.async_save(self._serialize())

    @callback
    def _changed(self) -> None:
        self._store.async_delay_save(self._serialize, 1)
        self._notify_listeners()

    @callback
    def _notify_listeners(self) -> None:
        for listener in list(self._listeners):
            listener()

    @callback
    def async_add_listener(self, listener: CALLBACK_TYPE) -> Callable[[], None]:
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    # ------------------------------------------------------------------ actions
    @callback
    def add_visit(self, source: str, gym: str | None = None) -> bool:
        today = dt_util.now().date()
        # Comptage automatique : une seule séance par jour (évite les faux positifs
        # quand le GPS fait des allers-retours autour de la zone). Le bouton compte toujours.
        if source == "gps" and self.last_visit == today:
            _LOGGER.debug("Séance déjà comptée aujourd'hui (%s ignorée)", gym)
            return False
        price = self.current_price()
        self.visits += 1
        self.accumulated = round(self.accumulated + price, 2)
        self.last_visit = today
        self.hass.bus.async_fire(
            EVENT_VISIT,
            {
                "source": source,
                "gym": GYMS[gym].name if gym else None,
                "price": price,
                "visits": self.visits,
            },
        )
        self._changed()
        if self.opt.get(CONF_NOTIFY_VISIT):
            self.hass.async_create_task(self._async_notify_visit(gym, price))
        return True

    def _lang(self) -> str:
        lang = (self.hass.config.language or "en").split("-")[0]
        return lang if lang in VISIT_MESSAGES else "en"

    def _fmt_euro(self, value: float) -> str:
        text = f"{value:.2f} €"
        return text.replace(".", ",") if self._lang() in ("fr", "de") else text

    def visit_notification(self, gym: str | None, price: float) -> tuple[str, str]:
        """(titre, message) de la notification de séance comptée."""
        lang = self._lang()
        values = {
            "salle": GYMS[gym].name if gym in GYMS else "",
            "prix": self._fmt_euro(price),
            "seances": self.visits,
            "rendement": f"{self.rendement:.0f}",
            "reste": self._fmt_euro(self.remaining),
        }
        template = self.opt.get(CONF_VISIT_MESSAGE) or VISIT_MESSAGES[lang]
        try:
            message = template.format(**values)
        except (KeyError, IndexError, ValueError):
            message = VISIT_MESSAGES[lang].format(**values)
        title = VISIT_TITLES[lang].format(**values) if values["salle"] else "Kletterkarte"
        return title, message

    async def _async_notify_visit(self, gym: str | None, price: float) -> None:
        title, message = self.visit_notification(gym, price)
        await self._async_send(message, title)

    async def _async_send(self, message: str, title: str | None = None) -> None:
        target = (self.opt.get(CONF_NOTIFY) or "").strip()
        if not target:
            return
        domain, _, service = target.partition(".")
        if not service:
            domain, service = "notify", domain
        data: dict[str, Any] = {"message": message}
        if title:
            data["title"] = title
        try:
            await self.hass.services.async_call(domain, service, data)
        except Exception:  # noqa: BLE001 — une notif ratée ne doit rien casser
            _LOGGER.exception("Notification impossible via %s", target)

    @callback
    def reset_counters(self) -> None:
        self.visits = 0
        self.accumulated = 0.0
        self.last_visit = None
        self._changed()

    @callback
    def set_visits(self, value: float) -> None:
        self.visits = max(0, int(value))
        self._changed()

    @callback
    def set_accumulated(self, value: float) -> None:
        self.accumulated = round(float(value), 2)
        self._changed()

    # ------------------------------------------------------------------ présence
    def gym_at(self, state: State | None) -> str | None:
        """Salle où se trouve la personne : d'abord par sa zone HA, sinon par ses coordonnées GPS."""
        if state is None:
            return None
        return self._gym_from_zone(state) or self._gym_from_gps(state)

    def _nearest_gym(self, lat: float, lon: float, max_dist: float | None) -> str | None:
        best: tuple[float, str] | None = None
        for gym_id in GYMS:
            g_lat, g_lon, radius = gym_coords(self.opt, gym_id)
            dist = distance(lat, lon, g_lat, g_lon)
            limit = radius if max_dist is None else max_dist
            if dist is not None and dist <= limit and (best is None or dist < best[0]):
                best = (dist, gym_id)
        return best[1] if best else None

    def _gym_from_zone(self, state: State) -> str | None:
        """La personne est dans une zone HA proche d'une salle (zones créées par
        l'intégration, ou zones existantes de l'utilisateur)."""
        if state.state in NON_ZONE_STATES:
            return None
        for zone in self.hass.states.async_all("zone"):
            if zone.name != state.state:
                continue
            lat, lon = zone.attributes.get("latitude"), zone.attributes.get("longitude")
            if lat is not None and lon is not None:
                return self._nearest_gym(float(lat), float(lon), ZONE_MATCH_DISTANCE)
        return None

    def _gym_from_gps(self, state: State) -> str | None:
        lat, lon = state.attributes.get("latitude"), state.attributes.get("longitude")
        if lat is None or lon is None:
            return None
        accuracy = min(float(state.attributes.get("gps_accuracy") or 0), MAX_ACCURACY_BONUS)
        best: tuple[float, str] | None = None
        for gym_id in GYMS:
            g_lat, g_lon, radius = gym_coords(self.opt, gym_id)
            dist = distance(float(lat), float(lon), g_lat, g_lon)
            if dist is not None and dist <= radius + accuracy and (best is None or dist < best[0]):
                best = (dist, gym_id)
        return best[1] if best else None

    @callback
    def _person_changed(self, event: Event[EventStateChangedData]) -> None:
        gym = self.gym_at(event.data["new_state"])
        if gym == self.current_gym:
            return
        previous, self.current_gym = self.current_gym, gym
        if gym is not None and previous is None:
            self.add_visit("gps", gym)
        self._notify_listeners()

    # ------------------------------------------------------------------ cycle de vie
    @callback
    def async_start(self) -> None:
        self._unsubs.append(
            async_track_time_change(self.hass, self._tick, second=0)
        )
        if person := self.opt.get(CONF_PERSON):
            # Position au démarrage : pas de séance comptée
            self.current_gym = self.gym_at(self.hass.states.get(person))
            self._unsubs.append(
                async_track_state_change_event(self.hass, [person], self._person_changed)
            )
        if (expiry := self.expiry) and expiry > dt_util.now():
            self._unsubs.append(
                async_track_point_in_time(self.hass, self._async_expired, expiry)
            )

    @callback
    def async_stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()

    @callback
    def _tick(self, now: datetime) -> None:
        """Toutes les minutes : ne pousse les entités que si le prix bascule."""
        price = self.current_price(now)
        if price != getattr(self, "_last_price", None):
            self._last_price = price
            self._notify_listeners()

    async def _async_expired(self, _now: datetime) -> None:
        self.hass.bus.async_fire(EVENT_EXPIRED, {"visits": self.visits, "rendement": self.rendement})
        await self._async_send(self.opt[CONF_EXPIRY_MESSAGE])
