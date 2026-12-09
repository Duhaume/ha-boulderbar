"""Configuration via l'UI : un menu d'options par thème."""
from __future__ import annotations

from typing import Any

try:  # Home Assistant 2026.12+ : probatio remplace voluptuous (même API)
    import probatio as vol
except ImportError:  # versions précédentes
    import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector as sel

from .const import (
    ABO_PRICES,
    CATEGORIES,
    CONF_CARD_END,
    CONF_CARD_PRICE,
    CONF_CATEGORY,
    CONF_CREATE_ZONES,
    CONF_DURATION,
    CONF_EXPIRY_MESSAGE,
    CONF_GYM_COORDS,
    CONF_HAPPY_UNTIL,
    CONF_LOCATIONS,
    CONF_NOTIFY,
    CONF_NOTIFY_TIME,
    CONF_NOTIFY_VISIT,
    CONF_PERSON,
    CONF_PRICE_HAPPY,
    CONF_PRICE_NORMAL,
    CONF_RADIUS,
    CONF_REGION,
    CONF_RESET,
    CONF_VISIT_MESSAGE,
    VISIT_MESSAGES,
    CONF_START,
    CONF_WORKDAY,
    DEFAULTS,
    DOMAIN,
    DURATIONS,
    GYMS,
    PRICES_AS_OF,
    REGION_WEST,
    REGION_WIEN,
    SINGLE_PRICES,
)

CONF_GYM = "gym"
CONF_LOCATION = "location"
CONF_RESTORE = "restore_default"


def _gyms_selector(multiple: bool) -> sel.SelectSelector:
    return sel.SelectSelector(
        sel.SelectSelectorConfig(
            options=[sel.SelectOptionDict(value=k, label=g.name) for k, g in GYMS.items()],
            multiple=multiple,
            mode=sel.SelectSelectorMode.LIST if multiple else sel.SelectSelectorMode.DROPDOWN,
        )
    )


def _select(options: tuple[str, ...], key: str) -> sel.SelectSelector:
    return sel.SelectSelector(
        sel.SelectSelectorConfig(
            options=list(options), translation_key=key, mode=sel.SelectSelectorMode.DROPDOWN
        )
    )


def _euro() -> sel.NumberSelector:
    return sel.NumberSelector(
        sel.NumberSelectorConfig(
            min=0, max=5000, step=0.1, unit_of_measurement="€", mode=sel.NumberSelectorMode.BOX
        )
    )


def _fmt(value: float) -> str:
    return f"{value:.2f} €".replace(".", ",")


def _opt(key: str, current: dict[str, Any]) -> vol.Optional:
    """Champ optionnel pré-rempli mais effaçable."""
    return vol.Optional(key, description={"suggested_value": current.get(key)})


class BoulderBarConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title="BoulderBar", data={}, options=user_input)
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_LOCATIONS, default=["262", "263", "264", "265"]
                    ): _gyms_selector(True)
                }
            ),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return BoulderBarOptionsFlow()


class BoulderBarOptionsFlow(OptionsFlow):
    """Menu : chaque sous-écran revient au menu, « Enregistrer » applique tout."""

    def __init__(self) -> None:
        self._opts: dict[str, Any] | None = None
        self._reset = False
        self._gym: str | None = None

    @property
    def opts(self) -> dict[str, Any]:
        if self._opts is None:
            self._opts = {**DEFAULTS, **self.config_entry.options}
        return self._opts

    def _update(self, user_input: dict[str, Any], optional_keys: tuple[str, ...] = ()) -> None:
        for key in optional_keys:  # un champ vidé est absent de user_input
            self.opts.pop(key, None)
        self.opts.update(user_input)

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(
            step_id="init",
            menu_options=[
                "salles",
                "tarifs",
                "abonnement",
                "presence",
                "coordonnees",
                "notifications",
                "save",
            ],
        )

    async def async_step_save(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if self._reset and (data := getattr(self.config_entry, "runtime_data", None)):
            data.card.reset_counters()
            await data.card.async_flush()
        return self.async_create_entry(data=self.opts)

    # -------------------------------------------------------------- salles
    async def async_step_salles(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._update(user_input)
            return await self.async_step_init()
        return self.async_show_form(
            step_id="salles",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_LOCATIONS, default=self.opts[CONF_LOCATIONS]
                    ): _gyms_selector(True)
                }
            ),
        )

    # -------------------------------------------------------------- tarifs
    async def async_step_tarifs(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._update(user_input, (CONF_PRICE_NORMAL, CONF_PRICE_HAPPY, CONF_WORKDAY))
            return await self.async_step_init()
        o = self.opts
        normal, happy = SINGLE_PRICES[o[CONF_REGION]][o[CONF_CATEGORY]]
        return self.async_show_form(
            step_id="tarifs",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_REGION, default=o[CONF_REGION]): _select(
                        (REGION_WIEN, REGION_WEST), "region"
                    ),
                    vol.Required(CONF_CATEGORY, default=o[CONF_CATEGORY]): _select(
                        CATEGORIES, "category"
                    ),
                    _opt(CONF_PRICE_NORMAL, o): _euro(),
                    _opt(CONF_PRICE_HAPPY, o): _euro(),
                    vol.Required(CONF_HAPPY_UNTIL, default=o[CONF_HAPPY_UNTIL]): sel.TimeSelector(),
                    _opt(CONF_WORKDAY, o): sel.EntitySelector(
                        sel.EntitySelectorConfig(domain="binary_sensor")
                    ),
                }
            ),
            description_placeholders={
                "normal": _fmt(normal),
                "happy": _fmt(happy),
                "as_of": PRICES_AS_OF,
            },
        )

    # -------------------------------------------------------------- abonnement
    async def async_step_abonnement(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input = dict(user_input)
            reset = bool(user_input.pop(CONF_RESET, False))
            duration = user_input[CONF_DURATION]
            if duration == "custom" and not user_input.get(CONF_CARD_PRICE):
                errors[CONF_CARD_PRICE] = "price_required"
            elif duration == "custom" and not user_input.get(CONF_CARD_END):
                errors[CONF_CARD_END] = "end_required"
            elif (
                duration not in ("none", "custom")
                and not user_input.get(CONF_START)
                and not user_input.get(CONF_CARD_END)
            ):
                errors[CONF_START] = "start_required"
            if not errors:
                self._reset = self._reset or reset
                self._update(user_input, (CONF_START, CONF_CARD_PRICE, CONF_CARD_END))
                return await self.async_step_init()
        o = {**self.opts, **(user_input or {})}
        table = ABO_PRICES[o[CONF_REGION]][o[CONF_CATEGORY]]
        prices = " · ".join(
            f"{'Boulderticket' if k == 'ticket' else k + ' mois'} : {int(v)} €"
            for k, v in table.items()
        )
        return self.async_show_form(
            step_id="abonnement",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_DURATION, default=o[CONF_DURATION]): _select(
                        DURATIONS, "duration"
                    ),
                    _opt(CONF_START, o): sel.DateSelector(),
                    _opt(CONF_CARD_PRICE, o): _euro(),
                    _opt(CONF_CARD_END, o): sel.DateSelector(),
                    vol.Optional(CONF_RESET, default=False): sel.BooleanSelector(),
                }
            ),
            errors=errors,
            description_placeholders={"prices": prices, "as_of": PRICES_AS_OF},
        )

    # -------------------------------------------------------------- présence
    async def async_step_presence(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._update(user_input, (CONF_PERSON,))
            return await self.async_step_init()
        o = self.opts
        return self.async_show_form(
            step_id="presence",
            data_schema=vol.Schema(
                {
                    _opt(CONF_PERSON, o): sel.EntitySelector(
                        sel.EntitySelectorConfig(domain="person")
                    ),
                    vol.Required(CONF_RADIUS, default=o[CONF_RADIUS]): sel.NumberSelector(
                        sel.NumberSelectorConfig(
                            min=20, max=1000, step=10, unit_of_measurement="m",
                            mode=sel.NumberSelectorMode.BOX,
                        )
                    ),
                    vol.Required(CONF_CREATE_ZONES, default=o[CONF_CREATE_ZONES]): sel.BooleanSelector(),
                }
            ),
        )

    # -------------------------------------------------------------- coordonnées
    async def async_step_coordonnees(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            self._gym = user_input[CONF_GYM]
            return await self.async_step_coordonnees_salle()
        return self.async_show_form(
            step_id="coordonnees",
            data_schema=vol.Schema({vol.Required(CONF_GYM): _gyms_selector(False)}),
        )

    async def async_step_coordonnees_salle(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        from .card import gym_coords  # import local : évite un cycle au chargement

        assert self._gym is not None
        coords = dict(self.opts.get(CONF_GYM_COORDS, {}))
        if user_input is not None:
            if user_input.get(CONF_RESTORE):
                coords.pop(self._gym, None)
            else:
                loc = user_input[CONF_LOCATION]
                coords[self._gym] = {
                    "latitude": round(float(loc["latitude"]), 6),
                    "longitude": round(float(loc["longitude"]), 6),
                    "radius": round(float(loc.get("radius") or self.opts[CONF_RADIUS])),
                }
            self.opts[CONF_GYM_COORDS] = coords
            return await self.async_step_init()
        lat, lon, radius = gym_coords(self.opts, self._gym)
        return self.async_show_form(
            step_id="coordonnees_salle",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_LOCATION,
                        default={"latitude": lat, "longitude": lon, "radius": radius},
                    ): sel.LocationSelector(sel.LocationSelectorConfig(radius=True)),
                    vol.Optional(CONF_RESTORE, default=False): sel.BooleanSelector(),
                }
            ),
            description_placeholders={"gym": GYMS[self._gym].name},
        )

    # -------------------------------------------------------------- notifications
    async def async_step_notifications(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        lang = (self.hass.config.language or "en").split("-")[0]
        if user_input is not None:
            self._update(user_input, (CONF_NOTIFY, CONF_VISIT_MESSAGE))
            return await self.async_step_init()
        o = self.opts
        return self.async_show_form(
            step_id="notifications",
            data_schema=vol.Schema(
                {
                    _opt(CONF_NOTIFY, o): sel.TextSelector(),
                    vol.Required(CONF_NOTIFY_TIME, default=o[CONF_NOTIFY_TIME]): sel.TimeSelector(),
                    vol.Required(CONF_EXPIRY_MESSAGE, default=o[CONF_EXPIRY_MESSAGE]): sel.TextSelector(),
                    vol.Required(CONF_NOTIFY_VISIT, default=o[CONF_NOTIFY_VISIT]): sel.BooleanSelector(),
                    _opt(CONF_VISIT_MESSAGE, o): sel.TextSelector(),
                }
            ),
            description_placeholders={
                "default_message": VISIT_MESSAGES.get(lang, VISIT_MESSAGES["en"]),
                "variables": "{salle}, {prix}, {seances}, {rendement}, {reste}",
            },
        )
