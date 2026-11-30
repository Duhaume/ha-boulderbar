"""Récupération de l'affluence des salles BoulderBar."""
from __future__ import annotations

import asyncio
import logging
from typing import Any

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import API_URL, DOMAIN, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)


class BoulderBarCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Interroge l'API une seule fois pour toutes les salles suivies."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, location_ids: list[str]
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self.location_ids = location_ids
        self._session = async_get_clientsession(hass)

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        if not self.location_ids:
            return {}
        try:
            async with asyncio.timeout(15):
                resp = await self._session.get(
                    API_URL, params={"locations": ",".join(self.location_ids)}
                )
                resp.raise_for_status()
                payload = await resp.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError) as err:
            raise UpdateFailed(f"API BoulderBar injoignable : {err}") from err

        if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
            raise UpdateFailed(f"Réponse inattendue : {payload!r}")

        return {str(item["id"]): item for item in payload["data"] if "id" in item}
