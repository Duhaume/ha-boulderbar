"""Entités de base et appareils."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .card import KletterKarte
from .const import DOMAIN


def card_device(entry: ConfigEntry) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, f"{entry.entry_id}_karte")},
        name="Kletterkarte",
        manufacturer="BoulderBar",
        model="Abonnement",
    )


def gyms_device(entry: ConfigEntry) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name="BoulderBar",
        manufacturer="BoulderBar",
        model="Affluence",
        configuration_url="https://boulderbar.net",
    )


class KarteEntity(Entity):
    """Entité poussée par KletterKarte (pas de polling)."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry: ConfigEntry, card: KletterKarte, key: str, name: str) -> None:
        self.card = card
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_name = name
        self._attr_device_info = card_device(entry)

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.card.async_add_listener(self.async_write_ha_state))
