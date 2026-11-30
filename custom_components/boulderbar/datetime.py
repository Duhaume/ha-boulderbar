"""Date/heure de fin de l'abonnement (remplace input_datetime.kletterkarte)."""
from __future__ import annotations

from datetime import datetime

from homeassistant.components.datetime import DateTimeEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import BoulderBarConfigEntry
from .entity import KarteEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BoulderBarConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([ExpiryDateTime(entry, entry.runtime_data.card, "expiry", "Fin d'abonnement")])


class ExpiryDateTime(KarteEntity, DateTimeEntity):
    _attr_icon = "mdi:calendar-alert"

    @property
    def native_value(self) -> datetime | None:
        return self.card.expiry

    async def async_set_value(self, value: datetime) -> None:
        self.card.set_expiry(value)
