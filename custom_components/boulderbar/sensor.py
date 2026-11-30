"""Capteurs : affluence des salles + indicateurs de la Kletterkarte."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import BoulderBarConfigEntry
from .card import KletterKarte
from .const import CONF_CATEGORY, CONF_DURATION, CONF_REGION, GYMS
from .coordinator import BoulderBarCoordinator
from .entity import KarteEntity, gyms_device

EURO = "€"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BoulderBarConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    data = entry.runtime_data
    entities: list[SensorEntity] = [
        CapacitySensor(entry, data.coordinator, loc_id)
        for loc_id in data.coordinator.location_ids
        if loc_id in GYMS
    ]
    entities += [KarteSensor(entry, data.card, desc) for desc in KARTE_SENSORS]
    async_add_entities(entities)


# --------------------------------------------------------------------- affluence
class CapacitySensor(CoordinatorEntity[BoulderBarCoordinator], SensorEntity):
    _attr_has_entity_name = True
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:account-group"

    def __init__(self, entry: BoulderBarConfigEntry, coordinator: BoulderBarCoordinator, loc_id: str) -> None:
        super().__init__(coordinator)
        self._loc_id = loc_id
        self._attr_unique_id = f"{entry.entry_id}_capacity_{loc_id}"
        self._attr_name = GYMS[loc_id].name
        self._attr_device_info = gyms_device(entry)

    @property
    def _item(self) -> dict[str, Any] | None:
        return (self.coordinator.data or {}).get(self._loc_id)

    @property
    def available(self) -> bool:
        return super().available and self._item is not None

    @property
    def native_value(self) -> int | None:
        item = self._item
        return int(item["capacity"]) if item and item.get("capacity") is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        item = self._item
        return {"url": item.get("url")} if item else None


# --------------------------------------------------------------------- Kletterkarte
@dataclass(frozen=True, kw_only=True)
class KarteSensorDesc:
    key: str
    name: str
    value: Callable[[KletterKarte], Any]
    unit: str | None = None
    device_class: SensorDeviceClass | None = None
    state_class: SensorStateClass | None = None
    icon: str | None = None
    attrs: Callable[[KletterKarte], dict[str, Any]] | None = None


KARTE_SENSORS: tuple[KarteSensorDesc, ...] = (
    KarteSensorDesc(
        key="current_price",
        name="Prix actuel",
        value=lambda c: c.current_price(),
        unit=EURO,
        device_class=SensorDeviceClass.MONETARY,
        icon="mdi:cash-clock",
        attrs=lambda c: {
            "happy_hour": c.is_happy_hour(),
            "happy_hour_jusqu_a": c.happy_until.strftime("%H:%M"),
            "tarif_normal": c.price_normal,
            "tarif_happy_hour": c.price_happy,
            "region": c.opt[CONF_REGION],
            "categorie": c.opt[CONF_CATEGORY],
        },
    ),
    KarteSensorDesc(
        key="card_price",
        name="Prix abonnement",
        value=lambda c: c.card_price,
        unit=EURO,
        device_class=SensorDeviceClass.MONETARY,
        icon="mdi:card-account-details",
        attrs=lambda c: {"duree": c.opt[CONF_DURATION]},
    ),
    KarteSensorDesc(
        key="card_start",
        name="Début d'abonnement",
        value=lambda c: c.card_start,
        device_class=SensorDeviceClass.DATE,
        icon="mdi:calendar-start",
    ),
    KarteSensorDesc(
        key="card_end",
        name="Fin d'abonnement",
        value=lambda c: c.card_end,
        device_class=SensorDeviceClass.DATE,
        icon="mdi:calendar-alert",
    ),
    KarteSensorDesc(
        key="rendement",
        name="Rendement",
        value=lambda c: c.rendement,
        unit=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:chart-line",
    ),
    KarteSensorDesc(
        key="remaining",
        name="Reste à amortir",
        value=lambda c: c.remaining,
        unit=EURO,
        device_class=SensorDeviceClass.MONETARY,
        icon="mdi:scale-balance",
    ),
    KarteSensorDesc(
        key="cost_per_visit",
        name="Coût par séance",
        value=lambda c: c.cost_per_visit,
        unit=EURO,
        device_class=SensorDeviceClass.MONETARY,
        icon="mdi:division",
    ),
    KarteSensorDesc(
        key="visits",
        name="Séances",
        value=lambda c: c.visits,
        state_class=SensorStateClass.TOTAL,
        icon="mdi:counter",
        attrs=lambda c: {"derniere_seance": c.last_visit.isoformat() if c.last_visit else None},
    ),
)


class KarteSensor(KarteEntity, SensorEntity):
    def __init__(self, entry: BoulderBarConfigEntry, card: KletterKarte, desc: KarteSensorDesc) -> None:
        super().__init__(entry, card, desc.key, desc.name)
        self._desc = desc
        self._attr_native_unit_of_measurement = desc.unit
        self._attr_device_class = desc.device_class
        self._attr_state_class = desc.state_class
        self._attr_icon = desc.icon

    @property
    def native_value(self) -> Any:
        return self._desc.value(self.card)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        return self._desc.attrs(self.card) if self._desc.attrs else None
