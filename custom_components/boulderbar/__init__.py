"""Intégration BoulderBar : affluence des salles + suivi de la Kletterkarte."""
from __future__ import annotations

from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .card import KletterKarte
from .const import CONF_LOCATIONS, DEFAULTS
from .coordinator import BoulderBarCoordinator
from .zones import async_remove_zones, async_sync_zones

PLATFORMS = [Platform.BINARY_SENSOR, Platform.BUTTON, Platform.NUMBER, Platform.SENSOR]


@dataclass
class BoulderBarData:
    coordinator: BoulderBarCoordinator
    card: KletterKarte


type BoulderBarConfigEntry = ConfigEntry[BoulderBarData]


async def async_setup_entry(hass: HomeAssistant, entry: BoulderBarConfigEntry) -> bool:
    opts = {**DEFAULTS, **entry.data, **entry.options}
    coordinator = BoulderBarCoordinator(hass, entry, list(opts.get(CONF_LOCATIONS, [])))
    await coordinator.async_config_entry_first_refresh()

    await async_sync_zones(hass, entry)

    card = KletterKarte(hass, entry)
    await card.async_load()

    entry.runtime_data = BoulderBarData(coordinator, card)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    card.async_start()
    entry.async_on_unload(card.async_stop)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: BoulderBarConfigEntry) -> bool:
    await entry.runtime_data.card.async_flush()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_reload(hass: HomeAssistant, entry: BoulderBarConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_remove_entry(hass: HomeAssistant, entry: BoulderBarConfigEntry) -> None:
    """Suppression de l'intégration : on retire aussi les zones des salles."""
    await async_remove_zones(hass, entry)
