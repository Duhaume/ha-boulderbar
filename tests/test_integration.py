from datetime import date, datetime, timedelta

from freezegun.api import FrozenDateTimeFactory

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed, async_mock_service

from custom_components.boulderbar.card import add_months
from custom_components.boulderbar.const import API_URL, DOMAIN, GYMS

TZ = "Europe/Vienna"
API_PAYLOAD = {"status": 1, "data": [
    {"id": "262", "capacity": 42, "title": "Hannovergasse", "url": "u"},
    {"id": "263", "capacity": 7, "title": "Hauptbahnhof", "url": "u"},
]}
HANNO = GYMS["262"]


def at(*args):
    return datetime(*args, tzinfo=dt_util.get_time_zone(TZ))


def val(hass, eid):
    st = hass.states.get(eid)
    assert st is not None, eid
    return st.state


async def _setup(hass, aioclient_mock):
    aioclient_mock.get(API_URL, json=API_PAYLOAD)
    hass.states.async_set("person.jb", "not_home", {"latitude": 48.0, "longitude": 16.0, "gps_accuracy": 10})
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"locations": ["262", "263"]})
    assert r["type"] == "create_entry"
    await hass.async_block_till_done()
    return r["result"]


async def _options(hass, entry, steps):
    """steps: liste (menu_item, user_input) puis enregistrement."""
    r = await hass.config_entries.options.async_init(entry.entry_id)
    assert r["type"] == "menu"
    for item, data in steps:
        r = await hass.config_entries.options.async_configure(r["flow_id"], {"next_step_id": item})
        if isinstance(data, list):  # sous-étapes successives
            for d in data:
                r = await hass.config_entries.options.async_configure(r["flow_id"], d)
        else:
            r = await hass.config_entries.options.async_configure(r["flow_id"], data)
        assert r["type"] == "menu", r
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"next_step_id": "save"})
    assert r["type"] == "create_entry"
    await hass.async_block_till_done()


def test_add_months():
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2026, 11, 30), 3) == date(2027, 2, 28)
    assert add_months(date(2026, 12, 1), 12) == date(2027, 12, 1)


async def test_full(hass: HomeAssistant, aioclient_mock, freezer: FrozenDateTimeFactory):
    await hass.config.async_set_time_zone(TZ)
    freezer.move_to(at(2026, 11, 30, 10, 0))  # lundi 10h
    calls = async_mock_service(hass, "notify", "mobile_app_pixel_10a")
    entry = await _setup(hass, aioclient_mock)

    assert val(hass, "sensor.boulderbar_hannovergasse") == "42"
    # tarif officiel adulte Wien, happy hour
    assert val(hass, "sensor.kletterkarte_prix_actuel") == "12.3"
    assert val(hass, "sensor.kletterkarte_prix_abonnement") == "0.0"

    await _options(hass, entry, [
        ("tarifs", {"region": "wien", "category": "adult", "price_happy": 12.0, "happy_hour_until": "11:00:00"}),
        ("abonnement", {"card_duration": "3", "card_start": "2026-11-30"}),
        ("presence", {"person": "person.jb", "radius": 100}),
        ("notifications", {"notify_service": "notify.mobile_app_pixel_10a", "notify_time": "09:00:00",
                           "expiry_message": "Mist ! Dein Kletterabo ist abgelaufen !"}),
    ])
    assert val(hass, "sensor.kletterkarte_prix_actuel") == "12.0"
    assert val(hass, "sensor.kletterkarte_prix_abonnement") == "260.0"
    assert val(hass, "sensor.kletterkarte_fin_d_abonnement") == "2027-02-28"

    # arrivée GPS à Hannovergasse
    hass.states.async_set("person.jb", "not_home", {"latitude": HANNO.latitude + 0.0003, "longitude": HANNO.longitude, "gps_accuracy": 15})
    await hass.async_block_till_done()
    assert val(hass, "binary_sensor.kletterkarte_a_la_salle") == "on"
    assert val(hass, "number.kletterkarte_seances") == "1"
    assert val(hass, "number.kletterkarte_valeur_cumulee") == "12.0"

    # sortie puis retour même jour -> ignoré
    hass.states.async_set("person.jb", "home", {"latitude": 48.0, "longitude": 16.0})
    hass.states.async_set("person.jb", "not_home", {"latitude": HANNO.latitude, "longitude": HANNO.longitude})
    await hass.async_block_till_done()
    assert val(hass, "number.kletterkarte_seances") == "1"

    # 11h01 : fin de la happy hour choisie
    freezer.move_to(at(2026, 11, 30, 11, 1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert val(hass, "sensor.kletterkarte_prix_actuel") == "14.5"
    await hass.services.async_call("button", "press", {"entity_id": "button.kletterkarte_ajouter_une_seance"}, blocking=True)
    assert val(hass, "number.kletterkarte_valeur_cumulee") == "26.5"
    assert val(hass, "sensor.kletterkarte_rendement") == "10.2"
    assert val(hass, "sensor.kletterkarte_reste_a_amortir") == "233.5"
    assert val(hass, "sensor.kletterkarte_cout_par_seance") == "130.0"

    # correction manuelle du nombre de séances (reprise de l'ancien compteur)
    await hass.services.async_call("number", "set_value", {"entity_id": "number.kletterkarte_seances", "value": 14}, blocking=True)
    assert val(hass, "number.kletterkarte_seances") == "14"
    assert val(hass, "sensor.kletterkarte_cout_par_seance") == "18.57"
    await hass.services.async_call("number", "set_value", {"entity_id": "number.kletterkarte_seances", "value": 2}, blocking=True)

    # coordonnées modifiées via l'UI
    await _options(hass, entry, [("coordonnees", [{"gym": "263"}, {"location": {"latitude": 48.1, "longitude": 16.1, "radius": 200}}])])
    assert entry.options["gym_coords"]["263"] == {"latitude": 48.1, "longitude": 16.1, "radius": 200}
    assert val(hass, "number.kletterkarte_valeur_cumulee") == "26.5"  # persistance après reload

    # expiration -> notification à 9h le jour de fin
    freezer.move_to(at(2027, 2, 28, 9, 0, 1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    expired = [c for c in calls if "abgelaufen" in c.data["message"]]
    assert len(expired) == 1

    # nouvelle carte 12 mois, prix perso, reset
    await _options(hass, entry, [("abonnement", {"card_duration": "12", "card_start": "2027-03-01", "card_price": 600, "reset_counters": True})])
    assert val(hass, "number.kletterkarte_seances") == "0"
    assert val(hass, "number.kletterkarte_valeur_cumulee") == "0.0"
    assert val(hass, "sensor.kletterkarte_prix_abonnement") == "600.0"
    assert val(hass, "sensor.kletterkarte_fin_d_abonnement") == "2028-03-01"


async def test_abonnement_validation(hass, aioclient_mock):
    entry = await _setup(hass, aioclient_mock)
    r = await hass.config_entries.options.async_init(entry.entry_id)
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"next_step_id": "abonnement"})
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"card_duration": "custom"})
    assert r["type"] == "form" and r["errors"] == {"card_price": "price_required"}
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"card_duration": "6"})
    assert r["errors"] == {"card_start": "start_required"}


async def test_zones(hass: HomeAssistant, aioclient_mock, freezer: FrozenDateTimeFactory):
    await hass.config.async_set_time_zone(TZ)
    freezer.move_to(at(2026, 12, 9, 18, 0))
    entry = await _setup(hass, aioclient_mock)

    # zones créées pour les salles suivies
    z = hass.states.get("zone.boulderbar_hannovergasse")
    assert z is not None and z.attributes["latitude"] == HANNO.latitude
    assert hass.states.get("zone.boulderbar_hauptbahnhof") is not None
    assert hass.states.get("zone.boulderbar_seestadt") is None

    await _options(hass, entry, [("presence", {"person": "person.jb", "radius": 100, "create_zones": True})])

    # l'app Companion met la personne dans la zone (sans coordonnées précises) -> séance
    hass.states.async_set("person.jb", "BoulderBar Hauptbahnhof", {"gps_accuracy": 800})
    await hass.async_block_till_done()
    assert val(hass, "binary_sensor.kletterkarte_a_la_salle") == "on"
    assert hass.states.get("binary_sensor.kletterkarte_a_la_salle").attributes["salle"] == "Hauptbahnhof"
    assert val(hass, "number.kletterkarte_seances") == "1"

    # ancienne zone de l'utilisateur, proche d'une salle -> reconnue aussi
    hass.states.async_set("person.jb", "not_home", {})
    hass.states.async_set("zone.ma_salle", "0", {"friendly_name": "Ma salle", "latitude": HANNO.latitude + 0.001, "longitude": HANNO.longitude, "radius": 80})
    freezer.move_to(at(2026, 12, 10, 18, 0))
    hass.states.async_set("person.jb", "Ma salle", {})
    await hass.async_block_till_done()
    assert val(hass, "number.kletterkarte_seances") == "2"

    # coordonnées modifiées -> zone déplacée
    await _options(hass, entry, [("coordonnees", [{"gym": "262"}, {"location": {"latitude": 48.2320, "longitude": 16.3680, "radius": 120}}])])
    z = hass.states.get("zone.boulderbar_hannovergasse")
    assert z.attributes["latitude"] == 48.232 and z.attributes["radius"] == 120

    # salle retirée -> zone supprimée ; option désactivée -> plus aucune zone
    await _options(hass, entry, [("salles", {"locations": ["262"]})])
    assert hass.states.get("zone.boulderbar_hauptbahnhof") is None
    await _options(hass, entry, [("presence", {"person": "person.jb", "radius": 100, "create_zones": False})])
    assert hass.states.get("zone.boulderbar_hannovergasse") is None

    # suppression de l'intégration -> zones retirées
    await _options(hass, entry, [("presence", {"person": "person.jb", "radius": 100, "create_zones": True})])
    assert hass.states.get("zone.boulderbar_hannovergasse") is not None
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("zone.boulderbar_hannovergasse") is None


async def test_visit_notification(hass: HomeAssistant, aioclient_mock, freezer: FrozenDateTimeFactory):
    await hass.config.async_set_time_zone(TZ)
    hass.config.language = "fr"
    freezer.move_to(at(2026, 12, 9, 18, 0))  # mercredi soir : 14,50 €
    calls = async_mock_service(hass, "notify", "mobile_app_pixel_10a")
    entry = await _setup(hass, aioclient_mock)
    await _options(hass, entry, [
        ("abonnement", {"card_duration": "1", "card_start": "2026-12-01", "card_price": 17.0}),
        ("presence", {"person": "person.jb", "radius": 100, "create_zones": True}),
        ("notifications", {"notify_service": "notify.mobile_app_pixel_10a", "notify_time": "09:00:00",
                           "expiry_message": "x", "notify_visit": True}),
    ])
    hass.states.async_set("person.jb", "BoulderBar Hannovergasse", {})
    await hass.async_block_till_done()
    assert len(calls) == 1
    assert calls[0].data["title"] == "Kletterkarte · Hannovergasse"
    assert calls[0].data["message"] == "1 séance comptée · 14,50 € · 85 % de rentabilité"

    # deuxième entrée le même jour : pas de séance, pas de notification
    hass.states.async_set("person.jb", "not_home", {})
    hass.states.async_set("person.jb", "BoulderBar Hannovergasse", {})
    await hass.async_block_till_done()
    assert len(calls) == 1 and val(hass, "number.kletterkarte_seances") == "1"

    # message personnalisé ; le bouton compte toujours
    await _options(hass, entry, [("notifications", {"notify_service": "notify.mobile_app_pixel_10a", "notify_time": "09:00:00",
                                                    "expiry_message": "x", "notify_visit": True,
                                                    "visit_message": "Séance {seances} – reste {reste}"})])
    await hass.services.async_call("button", "press", {"entity_id": "button.kletterkarte_ajouter_une_seance"}, blocking=True)
    await hass.async_block_till_done()
    assert calls[-1].data["message"] == "Séance 2 – reste -12,00 €"
    assert calls[-1].data["title"] == "Kletterkarte"


def test_zone_collection_layouts():
    """Structure de hass.data["zone"] avant et après la réorganisation de HA."""
    from types import SimpleNamespace

    from custom_components.boulderbar.zones import zone_collection

    class Coll:
        async def async_create_item(self, data):  # pragma: no cover
            return data

    coll = Coll()
    assert zone_collection(SimpleNamespace(data={"zone": coll})) is coll  # <= 2026.2
    assert zone_collection(SimpleNamespace(data={"zone": SimpleNamespace(storage_collection=coll)})) is coll  # récent
    assert zone_collection(SimpleNamespace(data={})) is None
