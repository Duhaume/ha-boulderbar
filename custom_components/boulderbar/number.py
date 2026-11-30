"""Valeurs corrigeables à la main : valeur cumulée, nombre de séances."""
from __future__ import annotations

from typing import Any

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import BoulderBarConfigEntry
from .entity import KarteEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BoulderBarConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    card = entry.runtime_data.card
    async_add_entities(
        [
            AccumulatedNumber(entry, card, "accumulated", "Valeur cumulée"),
            VisitsNumber(entry, card, "visits", "Séances"),
        ]
    )


class AccumulatedNumber(KarteEntity, NumberEntity):
    _attr_mode = NumberMode.BOX
    _attr_native_min_value = 0
    _attr_native_max_value = 10000
    _attr_native_step = 0.01
    _attr_native_unit_of_measurement = "€"
    _attr_device_class = NumberDeviceClass.MONETARY
    _attr_icon = "mdi:piggy-bank"

    @property
    def native_value(self) -> float:
        return self.card.accumulated

    async def async_set_native_value(self, value: float) -> None:
        self.card.set_accumulated(value)


class VisitsNumber(KarteEntity, NumberEntity):
    """Nombre de séances sur la carte (remplace counter.kletter_schon_mal)."""

    _attr_mode = NumberMode.BOX
    _attr_native_min_value = 0
    _attr_native_max_value = 10000
    _attr_native_step = 1
    _attr_icon = "mdi:counter"

    @property
    def native_value(self) -> int:
        return self.card.visits

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        last = self.card.last_visit
        return {"derniere_seance": last.isoformat() if last else None}

    async def async_set_native_value(self, value: float) -> None:
        self.card.set_visits(value)
