# 🚧 WORK IN PROGRESS (WIP) — Kehitysversio 0.2.4 🚧

> **HUOMIO / WARNING:** Tämä integraatio on aktiivisessa kehitysvaiheessa (**Work In Progress**). Ominaisuudet, entiteettien nimet ja asetusrakenne voivat vielä muuttua versioiden välillä.

---

# Joukkoliikenne (Digitransit, Waltti & Digitraffic)

Home Assistant -integraatio (HACS), joka yhdistää **Digitransit Routing v2** -pysäkkiaikataulut, **Waltti Open Data GTFS-RT** -bussisijainnit sekä **Fintraffic Digitraffic** -rautatiekartan (kauko-, lähi- ja tavarajunat) yhteen kokonaisuuteen.

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=SnowyCrunchybar&repository=ha-joukkoliikenne&category=integration)

## Ominaisuudet (0.2.4)

* **Koko ruudun kartta + kelluvat suodattimet kartan päällä (`joukkoliikenne-map-card.js`):** Näyttää koko ruudun kokoisen live-kartan ja kelluvat painikkeet suoraan kartan päällä (*Kaikki*, *Junat*, *Bussit*, *Kaukojunat*, *Lähijunat*, *Tavarajunat²* sekä kaupunki-/suodatinvalinnat) omilla SVG-kuvakkeilla.
* **Luotettava Digitraffic REST -junahaku:** Hakee sijainnit (`/api/v1/train-locations/latest/`) ja junatyypit (`/api/v1/trains/latest/`) luotettavasti kauko-, lähi- ja tavarajunille.
* **Kaksivaiheinen käyttöönotto ja monen alueen tuki:** API-avaimet tallennetaan vain kerran, ja pysäkkejä/asemia voi lisätä vapaasti eri alueilta (*Waltti*, *HSL*, *Koko Suomi*).
