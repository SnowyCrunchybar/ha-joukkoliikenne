# 🚧 WORK IN PROGRESS (WIP) — Kehitysversio 0.2.9 🚧

> **HUOMIO / WARNING:** Tämä integraatio on aktiivisessa kehitysvaiheessa (**Work In Progress**). Ominaisuudet, entiteettien nimet ja asetusrakenne voivat vielä muuttua versioiden välillä.

---

# Joukkoliikenne

Home Assistant -integraatio (HACS), joka yhdistää **Digitransit Routing v2**, **Waltti GTFS-RT**, **Föli GTFS-RT** sekä **Fintraffic Digitraffic** -rautatiekartan.

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=SnowyCrunchybar&repository=ha-joukkoliikenne&category=integration)

## Ominaisuudet (0.2.9)

* **Kaikki suodattimet yhdessä palkissa:** *Kaikki*, *Kaukojuna*, *Lähijuna*, *Bussit*, *Metrot*, *Ratikat*, *Lautat* sekä *Tavarajunat / muu kalusto* (eroteltuna niin, että tavara ja muu kalusto ei näy oletuksena tai kun suodatat matkustajaliikenteeseen, mutta on valittavissa omasta painikkeestaan).
* **Pysyvä popup-ikkuna:** Karttamerkkien päivitys tapahtuu paikan päällä (`setLatLng` / `setIcon`), joten avattu tietokupla pysyy auki myös päivitysten yhteydessä.
* **Kaksivaiheinen kojelauta sivupalkkiin (`/joukkoliikenne-kartta`):**
  * **1. välilehti — Suosikit:** Pysäkki- ja linjasuodattimet, lähimmät ajoneuvot kartalla sekä lähtötaulukot aikataulu- ja viivetiedoilla.
  * **2. välilehti — Alueet & Kartta:** Koko ruudun kartta omilla SVG-kuvakkeilla, kelluvilla suodattimilla ja aluevalikolla.
