"""Valeurs éditables : tarifs, prix de l'abonnement, valeur cumulée."""
from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import BoulderBarConfigEntry
from .card import KletterKarte
from .entity import KarteEntity

# (champ, nom, max, icône)
NUMBERS = (
    ("card_price", "Prix abonnement", 5000, "mdi:card-account-details"),
    ("accumulated", "Valeur cumulée", 10000, "mdi:piggy-bank"),
    ("price_reduced", "Tarif réduit", 100, "mdi:weather-sunset-up"),
    ("price_normal", "Tarif normal", 100, "mdi:weather-night"),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BoulderBarConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    card = entry.runtime_data.card
    async_add_entities(KarteNumber(entry, card, *spec) for spec in NUMBERS)


class KarteNumber(KarteEntity, NumberEntity):
    _attr_mode = NumberMode.BOX
    _attr_native_min_value = 0
    _attr_native_step = 0.01
    _attr_native_unit_of_measurement = "€"
    _attr_device_class = NumberDeviceClass.MONETARY

    def __init__(
        self, entry: BoulderBarConfigEntry, card: KletterKarte, field: str, name: str, maximum: float, icon: str
    ) -> None:
        super().__init__(entry, card, field, name)
        self._field = field
        self._attr_native_max_value = maximum
        self._attr_icon = icon

    @property
    def native_value(self) -> float:
        return getattr(self.card, self._field)

    async def async_set_native_value(self, value: float) -> None:
        self.card.set_value(self._field, value)
