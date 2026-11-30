from datetime import datetime, timedelta

from freezegun.api import FrozenDateTimeFactory
import pytest

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed, async_mock_service

from custom_components.boulderbar.const import API_URL, DOMAIN

API_PAYLOAD = {"status": 1, "data": [
    {"id": "262", "capacity": 42, "title": "Hannovergasse", "url": "u"},
    {"id": "263", "capacity": 7, "title": "Hauptbahnhof", "url": "u"},
]}

OPTIONS = {
    "locations": ["262", "263"],
    "person": "person.jean_baptiste",
    "zones": ["zone.boulderbar_hanovergasse"],
    "notify_service": "notify.mobile_app_pixel_10a",
    "reduced_until_hour": 14,
    "one_visit_per_day": True,
}


async def _setup(hass, aioclient_mock):
    aioclient_mock.get(API_URL, json=API_PAYLOAD)
    hass.states.async_set("zone.boulderbar_hanovergasse", "0", {"friendly_name": "Boulderbar Hanovergasse", "latitude": 0, "longitude": 0, "radius": 50})
    hass.states.async_set("person.jean_baptiste", "not_home")
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], OPTIONS)
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    return result["result"]


def val(hass, eid):
    st = hass.states.get(eid)
    assert st is not None, eid
    return st.state


async def test_full(hass: HomeAssistant, aioclient_mock, freezer: FrozenDateTimeFactory):
    await hass.config.async_set_time_zone("Europe/Vienna")
    # lundi 10h -> tarif réduit
    freezer.move_to(datetime(2026, 11, 30, 10, 0, tzinfo=dt_util.get_time_zone("Europe/Vienna")))
    calls = async_mock_service(hass, "notify", "mobile_app_pixel_10a")
    entry = await _setup(hass, aioclient_mock)

    print(sorted(s.entity_id for s in hass.states.async_all() if "boulder" in s.entity_id or "kletter" in s.entity_id))
    assert val(hass, "sensor.boulderbar_hannovergasse") == "42"
    assert val(hass, "sensor.kletterkarte_prix_actuel") == "11.9"

    await hass.services.async_call("number", "set_value", {"entity_id": "number.kletterkarte_prix_abonnement", "value": 119}, blocking=True)

    # entrée en zone
    hass.states.async_set("person.jean_baptiste", "Boulderbar Hanovergasse")
    await hass.async_block_till_done()
    assert val(hass, "sensor.kletterkarte_seances") == "1"
    assert val(hass, "number.kletterkarte_valeur_cumulee") == "11.9"
    assert val(hass, "sensor.kletterkarte_rendement") == "10.0"
    assert val(hass, "sensor.kletterkarte_reste_a_amortir") == "107.1"

    # ressortie/rentrée même jour -> ignoré
    hass.states.async_set("person.jean_baptiste", "not_home")
    hass.states.async_set("person.jean_baptiste", "Boulderbar Hanovergasse")
    await hass.async_block_till_done()
    assert val(hass, "sensor.kletterkarte_seances") == "1"

    # soir : tarif normal, bouton manuel
    freezer.move_to(datetime(2026, 11, 30, 18, 0, tzinfo=dt_util.get_time_zone("Europe/Vienna")))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert val(hass, "sensor.kletterkarte_prix_actuel") == "13.9"
    await hass.services.async_call("button", "press", {"entity_id": "button.kletterkarte_ajouter_une_seance"}, blocking=True)
    assert val(hass, "number.kletterkarte_valeur_cumulee") == "25.8"
    assert val(hass, "sensor.kletterkarte_seances") == "2"

    # expiration -> notification
    exp = dt_util.utcnow() + timedelta(minutes=5)
    await hass.services.async_call("datetime", "set_value", {"entity_id": "datetime.kletterkarte_fin_d_abonnement", "datetime": exp.isoformat()}, blocking=True)
    freezer.tick(timedelta(minutes=6))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert len(calls) == 1 and "abgelaufen" in calls[0].data["message"]

    # persistance après rechargement
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert val(hass, "number.kletterkarte_valeur_cumulee") == "25.8"
    assert val(hass, "number.kletterkarte_prix_abonnement") == "119.0"

    # nouvelle carte
    await hass.services.async_call("button", "press", {"entity_id": "button.kletterkarte_nouvelle_carte"}, blocking=True)
    assert val(hass, "sensor.kletterkarte_seances") == "0"
    assert val(hass, "number.kletterkarte_valeur_cumulee") == "0.0"


async def test_options_flow(hass, aioclient_mock):
    entry = await _setup(hass, aioclient_mock)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] == "form"
    result = await hass.config_entries.options.async_configure(result["flow_id"], {**OPTIONS, "locations": ["262"]})
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    assert hass.states.get("sensor.boulderbar_hauptbahnhof") is None or hass.states.get("sensor.boulderbar_hauptbahnhof").state == "unavailable"
