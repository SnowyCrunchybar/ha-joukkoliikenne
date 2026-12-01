# 🚧 WORK IN PROGRESS (WIP) — Kehitysversio v0.2.1 🚧

> **HUOMIO / WARNING:** Tämä integraatio on aktiivisessa kehitysvaiheessa (**Work In Progress**). Ominaisuudet, entiteettien nimet ja asetusrakenne voivat vielä muuttua versioiden välillä.

---

# Joukkoliikenne (Digitransit, Waltti & Digitraffic)

Home Assistant -integraatio (HACS), joka yhdistää **Digitransit Routing v2** -pysäkkiaikataulut, **Waltti Open Data GTFS-RT** -bussisijainnit sekä **Fintraffic Digitraffic** -rautatiekartan (kauko-, lähi- ja tavarajunat) yhteen kokonaisuuteen.

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=SnowyCrunchybar&repository=ha-joukkoliikenne&category=integration)

## Uutta versiossa v0.2.1

* **Siistimmät nimet:** Pysäkkien nimistä karsitaan kaupungin nimi pois (esim. `Tikantori 2 seuraava lähtö`), ja kartalla näkyville kulkuneuvoille annetaan selkeät nimet (esim. `Bussi 15 — Keskusta`, `Kaukojuna IC 65 — Helsinki`). Pysäkin näyttönimeä voi myös muokata suoraan sen asetuksista.
* **Omat pudotusvalikot pysäkille ja linjalle (`select`):** Kojelaudassa voi suodattaa kartalla näkyvät bussit ja junat suoraan joko **Valitse pysäkki** -valikosta (esim. vain *Tikantori 2* vuorot) tai **Valitse linja** -valikosta (esim. vain linja *15* tai *27*).

## Tarvittavat API-avaimet

1. **Digitransit API-avain (pakollinen):** Hae ilmainen avain osoitteesta [portal-api.digitransit.fi](https://portal-api.digitransit.fi/). Kattaa koko Suomen pysäkit ja asemat.
2. **Waltti Client ID & Client Secret (valinnainen, Waltti-bussit kartalle):** Luo tunnukset osoitteessa [opendata.waltti.fi](https://opendata.waltti.fi/). Tuetut kaupungit: Jyväskylä, Tampere, Lahti, Joensuu ja Oulu.
3. **VR-junat (kauko-, lähi- ja tavarajunat):** Toimii suoraan avoimesta Fintraffic Digitraffic -rajapinnasta ilman erillistä API-avainta.
