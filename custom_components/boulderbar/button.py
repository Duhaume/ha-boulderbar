"""Bouton : ajouter une séance à la main."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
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
        [AddVisitButton(entry, entry.runtime_data.card, "add_visit", "Ajouter une séance")]
    )


class AddVisitButton(KarteEntity, ButtonEntity):
    """Ajoute une séance au tarif actuel (compte toujours, même déjà venu aujourd'hui)."""

    _attr_icon = "mdi:plus-circle"

    async def async_press(self) -> None:
        self.card.add_visit("manual")
