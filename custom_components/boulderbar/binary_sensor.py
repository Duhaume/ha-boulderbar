"""Présence à la salle, déduite des coordonnées GPS de la personne suivie."""
from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import BoulderBarConfigEntry
from .const import GYMS
from .entity import KarteEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BoulderBarConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([AtGymSensor(entry, entry.runtime_data.card, "at_gym", "À la salle")])


class AtGymSensor(KarteEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.PRESENCE
    _attr_icon = "mdi:account-check"

    @property
    def is_on(self) -> bool:
        return self.card.current_gym is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        gym = self.card.current_gym
        return {"salle": GYMS[gym].name if gym else None}
