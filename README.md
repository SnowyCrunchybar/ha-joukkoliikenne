# 🚧 WORK IN PROGRESS (WIP) — Kehitysversio 0.2.8 🚧

> **HUOMIO / WARNING:** Tämä integraatio on aktiivisessa kehitysvaiheessa (**Work In Progress**). Ominaisuudet, entiteettien nimet ja asetusrakenne voivat vielä muuttua versioiden välillä.

---

# Joukkoliikenne

Home Assistant -integraatio (HACS), joka yhdistää **Digitransit Routing v2**, **Waltti GTFS-RT**, **Föli GTFS-RT** sekä **Fintraffic Digitraffic** -rautatiekartan (kauko-, lähi- ja tavarajunat).

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=SnowyCrunchybar&repository=ha-joukkoliikenne&category=integration)

## Ominaisuudet (0.2.8)

* **Popup ei sulkeudu päivityksessä:** Karttamerkkien koordinaatit päivitetään olemassa oleviin markkereihin (`setLatLng`), joten klikattu tietokupla pysyy auki myös taustapäivitysten aikana.
* **Kauko-, lähi- ja tavarajunat:** Hakee Digitrafficista kauko-, lähi- (`Commuter`) ja tavarajunat (`Cargo`) omilla kuvakkeillaan ja suodattimillaan.
* **Waltti, Föli ja HSL:** Mukana Waltti-kaupungit (*Jyväskylä*, *Tampere*, *Lahti*, *Joensuu*, *Oulu*), **Föli (Turku)** ja **HSL (Helsinki)**.
