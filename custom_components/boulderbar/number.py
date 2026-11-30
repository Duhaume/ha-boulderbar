"""Valeur cumulée, corrigeable à la main."""
from __future__ import annotations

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
    async_add_entities(
        [AccumulatedNumber(entry, entry.runtime_data.card, "accumulated", "Valeur cumulée")]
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
