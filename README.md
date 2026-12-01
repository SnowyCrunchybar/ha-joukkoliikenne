# 🚧 WORK IN PROGRESS (WIP) — Kehitysversio 0.2.3 🚧

> **HUOMIO / WARNING:** Tämä integraatio on aktiivisessa kehitysvaiheessa (**Work In Progress**). Ominaisuudet, entiteettien nimet ja asetusrakenne voivat vielä muuttua versioiden välillä.

---

# Joukkoliikenne (Digitransit, Waltti & Digitraffic)

Home Assistant -integraatio (HACS), joka yhdistää **Digitransit Routing v2** -pysäkkiaikataulut, **Waltti Open Data GTFS-RT** -bussisijainnit sekä **Fintraffic Digitraffic** -rautatiekartan (kauko-, lähi- ja tavarajunat) yhteen kokonaisuuteen.

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=SnowyCrunchybar&repository=ha-joukkoliikenne&category=integration)

## Ominaisuudet (0.2.3)

* **Suodatettu pysäkki- ja asemahaku:** Karsii pois OpenStreetMap-rakennustunnisteet (`way:`, `node:`, `relation:`) ja hakee vain oikeat `GTFS`-pysäkit ja -asemat.
* **Automaattinen Joukkoliikenne-kojelauta sivupalkkiin (`/joukkoliikenne-kartta`):**
  * **⭐ Suosikit & Pysäkit:** Pysäkkikohtaiset lähtötaulukot, *Valitse pysäkki* & *Valitse linja* -suodattimet sekä valitut bussit ja junat kartalla.
  * **🌍 Kaikki linjat & Alueet:** Yhdisteltävät karttatasot (`Kaukojunat`, `Lähijunat`, `Matkustan tavarajunalla – näytä ne²`, `Waltti-kaupungit` sekä `Kaikki alueet ja kulkuneuvot`).
* **Siistimmät nimet ja custom SVG-ikonit:** Selkeät kulkuneuvokohtaiset karttakuvakkeet sekä siistityt pysäkki- ja linjanimet.

## Tarvittavat API-avaimet

1. **Digitransit API-avain (pakollinen):** Hae ilmainen avain osoitteesta [portal-api.digitransit.fi](https://portal-api.digitransit.fi/). Kattaa koko Suomen pysäkit ja asemat.
2. **Waltti Client ID & Client Secret (valinnainen, Waltti-bussit kartalle):** Luo tunnukset osoitteessa [opendata.waltti.fi](https://opendata.waltti.fi/). Tuetut kaupungit: Jyväskylä, Tampere, Lahti, Joensuu ja Oulu.
3. **VR-junat (kauko-, lähi- ja tavarajunat):** Toimii suoraan avoimesta Fintraffic Digitraffic -rajapinnasta ilman erillistä API-avainta.
