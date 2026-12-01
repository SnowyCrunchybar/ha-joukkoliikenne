# 🚧 WORK IN PROGRESS (WIP) — Kehitysversio 0.2.7 🚧

> **HUOMIO / WARNING:** Tämä integraatio on aktiivisessa kehitysvaiheessa (**Work In Progress**). Ominaisuudet, entiteettien nimet ja asetusrakenne voivat vielä muuttua versioiden välillä.

---

# Joukkoliikenne (Digitransit, Waltti & Digitraffic)

Home Assistant -integraatio (HACS), joka yhdistää **Digitransit Routing v2** -pysäkkiaikataulut, **Waltti Open Data GTFS-RT** -bussisijainnit sekä **Fintraffic Digitraffic** -rautatiekartan (kauko-, lähi- ja tavarajunat) yhteen kokonaisuuteen.

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=SnowyCrunchybar&repository=ha-joukkoliikenne&category=integration)

## Ominaisuudet (0.2.7)

* **Aikataulun mukainen lähtöaika ja viive/myöhästyminen:** Lähtötaulukoissa ja sensoreissa näkyy sekä aikataulun mukainen aika (`scheduled_departure`) että reaaliaikainen aika (`realtime_departure`) ja myöhästyminen minuuteissa (`delay_minutes` / `status_text`, esim. `Aikataulussa`, `+3 min myöhässä`).
* **Koko ruudun kartta (`panel: true`) ilman OSM 403 -estoa:** Käyttää Esri World Street Map -laattoja (tumman CSS-suodatuksen kera) ilman `403 Access blocked` -estoa ja piirtää ajoneuvot omilla SVG-kuvakkeilla sekä kelluvilla suodattimilla (*Kaikki*, *Junat*, *Bussit*, *Kaukojunat*, *Lähijunat*, *Tavarajunat²* sekä Waltti-kaupunkivalikko).
* **Kaksivaiheinen kojelauta sivupalkkiin (`/joukkoliikenne-kartta`):**
  * **1. välilehti — Suosikit:** Pysäkki- ja linjasuodattimet, lähimmät ajoneuvot kartalla sekä pysäkkikohtaiset lähtötaulukot.
  * **2. välilehti — Alueet & Kartta:** Koko ruudun live-kartta omilla SVG-kuvakkeilla ja suodattimilla.
