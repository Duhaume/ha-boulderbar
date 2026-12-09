# BoulderBar for Home Assistant

Custom integration for the Austrian [BoulderBar](https://boulderbar.net) climbing gyms:

- **Live capacity** of the gyms you pick (one sensor per gym, polled every 5 min).
- **Kletterkarte tracker**: current entry price (regular / happy hour), subscription price (1/3/6/12 months, Boulderticket or custom), start/end dates, visits, accumulated value, return on the card, remaining amount to break even, cost per visit, phone notification on expiry.
- **Gym zones created automatically**: one Home Assistant zone per tracked gym (`zone.boulderbar_<gym>`), kept in sync with the coordinates. Entering one counts a visit; the GPS position is a fallback.
- Official price list (boulderbar.net, valid since 1 Aug 2026) built in, every price overridable.

## Installation

[![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Duhaume&repository=ha-boulderbar&category=integration)

Or in HACS: ⋮ → *Custom repositories* → `https://github.com/Duhaume/ha-boulderbar`, type *Integration*. Download **BoulderBar**, restart Home Assistant, then
*Settings → Devices & services → Add integration → BoulderBar*.

Manual: copy `custom_components/boulderbar` into your `config/custom_components/`.

> Upgrading from 1.x: remove the `boulderbar:` block from `configuration.yaml` and delete the old `sensor.boulderbar_*` entities before adding the integration, so the new ones keep the same entity IDs.

## Screenshots

| Options | Subscription | Kletterkarte device |
| -- | -- | -- |
| ![Options menu](docs/options.png) | ![Subscription](docs/abonnement.png) | ![Kletterkarte](docs/kletterkarte.png) |

## Configuration UI

*Settings → Devices & services → BoulderBar → Configure* opens a menu; each screen returns to the menu, **Save** applies everything.

| Screen | Settings |
| -- | -- |
| Tracked gyms | Gyms exposed as capacity sensors |
| Entry price & happy hour | Region (Wien & St. Pölten / Salzburg & Linz), category (adult, student, youth, child), optional price overrides, happy-hour end time (default 15:00), optional workday sensor to exclude public holidays |
| Subscription | Duration (none, 1/3/6/12 months, Boulderticket, custom), start date, optional price override, optional end date, *new card* reset |
| Presence detection | `person.*` entity, default radius, create gym zones in Home Assistant. Automatic counting is limited to **one visit per day** (the manual button always counts) |
| Gym coordinates | Map picker (position + radius) per gym, restore default |
| Notifications | Notify service (e.g. `notify.mobile_app_pixel_10a`), expiry reminder (time + message), **notification on every counted visit** (e.g. *1 séance comptée · 14,50 € · 85 % de rentabilité*), customizable with `{salle}` `{prix}` `{seances}` `{rendement}` `{reste}` |

Built-in coordinates are approximate — check them on the map once.

### Why real zones?

The Companion app only reports your location promptly when you enter or leave a **Home Assistant zone** (geofencing). Without a zone at the gym, the phone may not send any position while you are there, so the visit would be missed. The integration therefore creates the zones itself (option enabled by default) and removes them when the integration is deleted. Zones you created yourself near a gym are recognized too.

## Entities

Device **BoulderBar**: `sensor.boulderbar_<gym>` — capacity in %.

Device **Kletterkarte**

| Entity | |
| -- | -- |
| `sensor.kletterkarte_prix_actuel` | Current entry price (attributes: happy hour, both prices, profile) |
| `sensor.kletterkarte_prix_abonnement` | Subscription price |
| `sensor.kletterkarte_debut_d_abonnement` / `_fin_d_abonnement` | Dates |
| `number.kletterkarte_seances` | Visits on this card (editable, e.g. to carry over an old counter) |
| `number.kletterkarte_valeur_cumulee` | Sum of entry prices saved (editable) |
| `sensor.kletterkarte_rendement` | Accumulated value / subscription price, % |
| `sensor.kletterkarte_reste_a_amortir` | Subscription price − accumulated value |
| `sensor.kletterkarte_cout_par_seance` | Subscription price / visits |
| `binary_sensor.kletterkarte_a_la_salle` | Person is inside a gym radius (attribute `salle`) |
| `button.kletterkarte_ajouter_une_seance` | Manual visit at the current price |

Counters are stored by the integration and survive restarts.

## Events

- `boulderbar_visit` — `source` (`gps`/`manual`), `gym`, `price`, `visits`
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
      - number.kletterkarte_seances
      - number.kletterkarte_valeur_cumulee
      - sensor.kletterkarte_prix_abonnement
      - sensor.kletterkarte_rendement
      - sensor.kletterkarte_reste_a_amortir
      - sensor.kletterkarte_fin_d_abonnement
      - button.kletterkarte_ajouter_une_seance
```

## Disclaimer

Unofficial integration, not affiliated with boulderbar. Capacity comes from the public endpoint used by boulderbar.net.

## Development

```bash
pip install pytest-homeassistant-custom-component
pytest
```

Data source: `https://boulderbar.net/wp-json/boulderbar/v1/capacity?locations=<ids>` (ids in `const.py`).
