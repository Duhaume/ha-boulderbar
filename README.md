# BoulderBar for Home Assistant

Custom integration for the Austrian [BoulderBar](https://boulderbar.net) climbing gyms:

- **Live capacity** of the gyms you pick (one sensor per gym, polled every 5 min).
- **Kletterkarte tracker**: current entry price, visits, accumulated value, return on your subscription, remaining amount to break even, expiry date with phone notification.
- **Automatic visit counting** when a person enters one of your gym zones.

## Installation

HACS → Custom repositories → `https://github.com/Duhaume/home-assitant-boulderbar-integration` (type *Integration*), install, restart, then
*Settings → Devices & services → Add integration → BoulderBar*.

Manual: copy `custom_components/boulderbar` into your `config/custom_components/`.

> Upgrading from 1.x: remove the `boulderbar:` block from `configuration.yaml` and delete the old `sensor.boulderbar_*` entities before adding the integration, so the new ones keep the same entity IDs.

## Options

| Option | Description |
| -- | -- |
| Tracked gyms | Gyms exposed as capacity sensors |
| Tracked person | `person.*` entity whose zone changes count as visits |
| Gym zones | `zone.*` entities — entering one adds a visit at the current price |
| Notify service | e.g. `notify.mobile_app_pixel_10a`, called when the subscription expires |
| Expiry message | Notification text |
| Reduced price until | Hour (Mon–Fri) before which the reduced price applies (default 14) |
| Max one zone visit per day | Ignores GPS flapping / re-entries the same day (manual button always counts) |

## Entities

Device **BoulderBar**

| Entity | |
| -- | -- |
| `sensor.boulderbar_<gym>` | Capacity in % |

Device **Kletterkarte**

| Entity | Replaces (old YAML setup) |
| -- | -- |
| `sensor.kletterkarte_prix_actuel` | `sensor.kletter_preis_gerade` |
| `sensor.kletterkarte_rendement` | `sensor.kletter_karte_rendement` |
| `sensor.kletterkarte_reste_a_amortir` | `sensor.kletter_karte_equivalent` |
| `sensor.kletterkarte_seances` | `counter.kletter_schon_mal` |
| `number.kletterkarte_valeur_cumulee` | `input_number.karte_sensor` |
| `number.kletterkarte_prix_abonnement` | `input_number.karte_preis` |
| `number.kletterkarte_tarif_reduit` / `_tarif_normal` | hard-coded 11.90 / 13.90 |
| `datetime.kletterkarte_fin_d_abonnement` | `input_datetime.kletterkarte` |
| `button.kletterkarte_ajouter_une_seance` | `input_button.kletterzeit` |
| `button.kletterkarte_nouvelle_carte` | — resets visits and accumulated value |

All card values are stored by the integration and survive restarts.

## Events

- `boulderbar_visit` — `source` (`zone`/`manual`), `zone`, `price`, `visits`
- `boulderbar_card_expired` — `visits`, `rendement`

## Example dashboard

```yaml
type: grid
cards:
  - type: gauge
    entity: sensor.boulderbar_hannovergasse
    severity: {green: 0, yellow: 45, red: 70}
  - type: entities
    title: Kletterkarte
    entities:
      - sensor.kletterkarte_prix_actuel
      - sensor.kletterkarte_seances
      - number.kletterkarte_valeur_cumulee
      - number.kletterkarte_prix_abonnement
      - sensor.kletterkarte_rendement
      - sensor.kletterkarte_reste_a_amortir
      - datetime.kletterkarte_fin_d_abonnement
      - button.kletterkarte_ajouter_une_seance
```

## Development

```bash
pip install pytest-homeassistant-custom-component
pytest
```

Data source: `https://boulderbar.net/wp-json/boulderbar/v1/capacity?locations=<ids>` (ids in `const.py`).
