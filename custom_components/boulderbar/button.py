"""Boutons : séance manuelle, nouvelle carte."""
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
    card = entry.runtime_data.card
    async_add_entities(
        [
            AddVisitButton(entry, card, "add_visit", "Ajouter une séance"),
            NewCardButton(entry, card, "new_card", "Nouvelle carte"),
        ]
    )


class AddVisitButton(KarteEntity, ButtonEntity):
    """Ajoute une séance au tarif actuel (remplace input_button.kletterzeit)."""

    _attr_icon = "mdi:plus-circle"

    async def async_press(self) -> None:
        self.card.add_visit("manual")


class NewCardButton(KarteEntity, ButtonEntity):
    """Remet séances et valeur cumulée à zéro. Prix et date de fin inchangés."""

    _attr_icon = "mdi:card-plus"

    async def async_press(self) -> None:
        self.card.reset_card()
