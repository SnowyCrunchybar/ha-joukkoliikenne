# 🚧 WORK IN PROGRESS (WIP) — Kehitysversio 0.2.6 🚧

> **HUOMIO / WARNING:** Tämä integraatio on aktiivisessa kehitysvaiheessa (**Work In Progress**). Ominaisuudet, entiteettien nimet ja asetusrakenne voivat vielä muuttua versioiden välillä.

---

# Joukkoliikenne (Digitransit, Waltti & Digitraffic)

Home Assistant -integraatio (HACS), joka yhdistää **Digitransit Routing v2** -pysäkkiaikataulut, **Waltti Open Data GTFS-RT** -bussisijainnit sekä **Fintraffic Digitraffic** -rautatiekartan (kauko-, lähi- ja tavarajunat) yhteen kokonaisuuteen.

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=SnowyCrunchybar&repository=ha-joukkoliikenne&category=integration)

## Ominaisuudet (0.2.6)

* **Kaksivaiheinen kojelauta sivupalkkiin (`/joukkoliikenne-kartta`):**
  * **1. välilehti — Suosikit:** Pysäkki- ja linjasuodattimet, lähimmät ajoneuvot kartalla sekä pysäkkikohtaiset lähtötaulukot (korjattu Jinja-templaatti ilman `UndefinedError`-virheitä).
  * **2. välilehti — Alueet & Kartta (`panel: true`):** Koko ruudun live-kartta omilla SVG-kuvakkeilla ja suoraan kartan päällä kelluvilla painikkeilla (*Kaikki*, *Junat*, *Bussit*, *Kaukojunat*, *Lähijunat*, *Tavarajunat²* sekä Waltti-kaupunkivalinnat ja OpenStreetMap-laatat ilman API-avainvaatimusta).
* **Varma custom-elementin lataus (`add_extra_js_url`):** Lataa `joukkoliikenne-map-card.js`-kortin luotettavasti ilman `Custom element doesn't exist`-virhettä.
* **Luotettava VR-junien haku:** Hakee sijainnit (`/api/v1/train-locations/latest/`) ja junatyypit (`/api/v1/trains/latest/`) Digitrafficista kauko-, lähi- ja tavarajunille.
