"""Logique de la Kletterkarte : tarifs, séances, rendement, zones, expiration."""
from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.event import (
    async_track_point_in_time,
    async_track_state_change_event,
    async_track_time_change,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    CONF_EXPIRY_MESSAGE,
    CONF_NOTIFY,
    CONF_ONE_PER_DAY,
    CONF_PERSON,
    CONF_REDUCED_UNTIL,
    CONF_ZONES,
    DEFAULT_EXPIRY_MESSAGE,
    DEFAULT_ONE_PER_DAY,
    DEFAULT_PRICE_NORMAL,
    DEFAULT_PRICE_REDUCED,
    DEFAULT_REDUCED_UNTIL,
    EVENT_EXPIRED,
    EVENT_VISIT,
    STORAGE_KEY,
    STORAGE_VERSION,
)

_LOGGER = logging.getLogger(__name__)

# Valeurs numériques modifiables depuis les entités number
EDITABLE_FIELDS = ("price_reduced", "price_normal", "card_price", "accumulated")


class KletterKarte:
    """État persistant de la carte + automatismes (zones, expiration)."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{STORAGE_KEY}.{entry.entry_id}"
        )
        self.price_reduced: float = DEFAULT_PRICE_REDUCED
        self.price_normal: float = DEFAULT_PRICE_NORMAL
        self.card_price: float = 0.0
        self.accumulated: float = 0.0
        self.visits: int = 0
        self.expiry: datetime | None = None
        self.last_visit: date | None = None

        self._listeners: list[CALLBACK_TYPE] = []
        self._unsubs: list[CALLBACK_TYPE] = []
        self._expiry_unsub: CALLBACK_TYPE | None = None

    # ------------------------------------------------------------------ stockage
    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        self.price_reduced = float(data.get("price_reduced", self.price_reduced))
        self.price_normal = float(data.get("price_normal", self.price_normal))
        self.card_price = float(data.get("card_price", self.card_price))
        self.accumulated = float(data.get("accumulated", self.accumulated))
        self.visits = int(data.get("visits", self.visits))
        if exp := data.get("expiry"):
            self.expiry = dt_util.parse_datetime(exp)
        if last := data.get("last_visit"):
            self.last_visit = dt_util.parse_date(last)

    def _serialize(self) -> dict[str, Any]:
        return {
            "price_reduced": self.price_reduced,
            "price_normal": self.price_normal,
            "card_price": self.card_price,
            "accumulated": self.accumulated,
            "visits": self.visits,
            "expiry": self.expiry.isoformat() if self.expiry else None,
            "last_visit": self.last_visit.isoformat() if self.last_visit else None,
        }

    async def async_flush(self) -> None:
        """Écrit immédiatement (avant un rechargement de l'entrée)."""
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

    # ------------------------------------------------------------------ calculs
    @property
    def _opt(self) -> dict[str, Any]:
        return {**self.entry.data, **self.entry.options}

    def current_price(self, now: datetime | None = None) -> float:
        """Tarif réduit en semaine avant l'heure limite, sinon tarif normal."""
        now = now or dt_util.now()
        cutoff = int(self._opt.get(CONF_REDUCED_UNTIL, DEFAULT_REDUCED_UNTIL))
        if now.weekday() < 5 and now.hour < cutoff:
            return self.price_reduced
        return self.price_normal

    @property
    def rendement(self) -> float:
        if self.card_price <= 0:
            return 0.0
        return round(self.accumulated / self.card_price * 100, 1)

    @property
    def remaining(self) -> float:
        """Montant restant à « grimper » pour amortir la carte (négatif = bénéfice)."""
        return round(self.card_price - self.accumulated, 2)

    # ------------------------------------------------------------------ actions
    @callback
    def add_visit(self, source: str, zone: str | None = None) -> bool:
        today = dt_util.now().date()
        one_per_day = self._opt.get(CONF_ONE_PER_DAY, DEFAULT_ONE_PER_DAY)
        if source == "zone" and one_per_day and self.last_visit == today:
            _LOGGER.debug("Séance déjà comptée aujourd'hui, entrée dans %s ignorée", zone)
            return False

        price = self.current_price()
        self.visits += 1
        self.accumulated = round(self.accumulated + price, 2)
        self.last_visit = today
        self.hass.bus.async_fire(
            EVENT_VISIT,
            {"source": source, "zone": zone, "price": price, "visits": self.visits},
        )
        self._changed()
        return True

    @callback
    def reset_card(self) -> None:
        """Nouvelle carte : remet séances et valeur cumulée à zéro."""
        self.visits = 0
        self.accumulated = 0.0
        self.last_visit = None
        self._changed()

    @callback
    def set_value(self, field: str, value: float) -> None:
        if field not in EDITABLE_FIELDS:
            raise ValueError(field)
        setattr(self, field, round(float(value), 2))
        self._changed()

    @callback
    def set_expiry(self, value: datetime | None) -> None:
        self.expiry = value
        self._schedule_expiry()
        self._changed()

    # ------------------------------------------------------------------ automatismes
    @callback
    def async_start(self) -> None:
        # Rafraîchit le prix actuel à chaque heure pleine
        self._unsubs.append(
            async_track_time_change(self.hass, self._hourly_tick, minute=0, second=0)
        )
        if person := self._opt.get(CONF_PERSON):
            self._unsubs.append(
                async_track_state_change_event(self.hass, [person], self._person_changed)
            )
        self._schedule_expiry()

    @callback
    def async_stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        if self._expiry_unsub:
            self._expiry_unsub()
            self._expiry_unsub = None

    @callback
    def _hourly_tick(self, _now: datetime) -> None:
        self._notify_listeners()

    @callback
    def _person_changed(self, event: Event[EventStateChangedData]) -> None:
        new = event.data["new_state"]
        old = event.data["old_state"]
        if new is None or (old is not None and old.state == new.state):
            return
        for zone_id in self._opt.get(CONF_ZONES, []):
            zone = self.hass.states.get(zone_id)
            if zone is not None and new.state == zone.name:
                self.add_visit("zone", zone_id)
                return

    @callback
    def _schedule_expiry(self) -> None:
        if self._expiry_unsub:
            self._expiry_unsub()
            self._expiry_unsub = None
        if self.expiry and self.expiry > dt_util.utcnow():
            self._expiry_unsub = async_track_point_in_time(
                self.hass, self._async_expired, self.expiry
            )

    async def _async_expired(self, _now: datetime) -> None:
        self._expiry_unsub = None
        self.hass.bus.async_fire(EVENT_EXPIRED, {"visits": self.visits, "rendement": self.rendement})
        target = (self._opt.get(CONF_NOTIFY) or "").strip()
        if not target:
            return
        domain, _, service = target.partition(".")
        if not service:
            domain, service = "notify", domain
        message = self._opt.get(CONF_EXPIRY_MESSAGE) or DEFAULT_EXPIRY_MESSAGE
        try:
            await self.hass.services.async_call(domain, service, {"message": message})
        except Exception:  # noqa: BLE001 — une notif ratée ne doit rien casser
            _LOGGER.exception("Notification d'expiration impossible via %s", target)
