"""Zones Home Assistant des salles, créées et tenues à jour par l'intégration.

De vraies zones HA sont nécessaires : l'app Companion ne surveille (geofencing)
que les zones de Home Assistant. Sans elles, le téléphone ne remonte pas sa
position à l'arrivée à la salle et la présence n'est jamais détectée.
"""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .card import gym_coords
from .const import CONF_CREATE_ZONES, CONF_LOCATIONS, DEFAULTS, DOMAIN, GYMS

_LOGGER = logging.getLogger(__name__)

ZONE_ICON = "mdi:map-marker-radius"
ZONE_PREFIX = "BoulderBar"


def zone_collection(hass: HomeAssistant) -> Any | None:
    """Collection des zones créées depuis l'UI.

    Home Assistant la range sous hass.data["zone"] : directement jusqu'à 2026.2,
    dans un objet ZoneData (attribut storage_collection) ensuite. On gère les deux
    sans importer de nom interne, qui change d'une version à l'autre.
    """
    data = hass.data.get("zone")
    collection = getattr(data, "storage_collection", data)
    if collection is None or not hasattr(collection, "async_create_item"):
        return None
    return collection


def zone_name(gym_id: str) -> str:
    return f"{ZONE_PREFIX} {GYMS[gym_id].name}"


def _store(hass: HomeAssistant, entry: ConfigEntry) -> Store[dict[str, str]]:
    return Store(hass, 1, f"{DOMAIN}.zones.{entry.entry_id}")


async def async_sync_zones(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Crée / met à jour / supprime les zones selon les options."""
    collection = zone_collection(hass)
    if collection is None:
        _LOGGER.warning("Composant zone indisponible : zones des salles non créées")
        return

    opts: dict[str, Any] = {**DEFAULTS, **entry.data, **entry.options}
    store = _store(hass, entry)
    known: dict[str, str] = await store.async_load() or {}  # gym_id -> id de la zone
    wanted = set(opts[CONF_LOCATIONS]) if opts.get(CONF_CREATE_ZONES, True) else set()

    for gym_id in list(known):
        if gym_id not in wanted or known[gym_id] not in collection.data:
            if known[gym_id] in collection.data:
                await collection.async_delete_item(known[gym_id])
            known.pop(gym_id)

    for gym_id in sorted(wanted):
        if gym_id not in GYMS:
            continue
        lat, lon, radius = gym_coords(opts, gym_id)
        data = {
            "name": zone_name(gym_id),
            "latitude": lat,
            "longitude": lon,
            "radius": float(radius),
            "icon": ZONE_ICON,
            "passive": False,
        }
        if gym_id in known:
            current = collection.data[known[gym_id]]
            if any(current.get(k) != v for k, v in data.items()):
                await collection.async_update_item(known[gym_id], data)
        else:
            item = await collection.async_create_item(data)
            known[gym_id] = item["id"]

    await store.async_save(known)


async def async_remove_zones(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Supprime les zones créées par l'intégration (suppression de l'entrée)."""
    collection = zone_collection(hass)
    store = _store(hass, entry)
    known: dict[str, str] = await store.async_load() or {}
    if collection is not None:
        for zone_id in known.values():
            if zone_id in collection.data:
                await collection.async_delete_item(zone_id)
    await store.async_remove()
