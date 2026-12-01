# 🚧 WORK IN PROGRESS (WIP) — Kehitysversio v0.1.1 🚧

> **HUOMIO / WARNING:** Tämä integraatio on aktiivisessa kehitysvaiheessa (**Work In Progress**). Ominaisuudet, entiteettien nimet ja asetusrakenne voivat vielä muuttua versioiden välillä.

---

# Joukkoliikenne (Digitransit & Waltti GTFS-RT)

Home Assistant -integraatio (HACS), joka yhdistää **Digitransit Routing v2** -pysäkkiaikataulut ja **Waltti Open Data GTFS-RT** -ajoneuvosijainnit samaan pakettiin.

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=SnowyCrunchybar&repository=ha-joukkoliikenne&category=integration)

## Ominaisuudet (v0.1.1)

* **Kaksivaiheinen käyttöönotto:** API-avaimet syötetään vain kerran erilliseen *API-avaimet ja asetukset* -merkintään. Uusien pysäkkien lisääminen sujuu sen jälkeen suoraan pysäkkihaulla ilman avainten uudelleensyöttöä.
* **Pysäkkisensorit (`sensor`):** Seuraavan lähdön minuuttimäärä (12 tunnin aikaikkuna eteenpäin), tiivistetty lähtölista (`compact_departures`), linjanumero (`next_route`), määränpää (`next_headsign`) sekä tarkat vuorotiedot.
* **Reaaliaikainen bussiseuranta kartalla (`device_tracker`):** Suodattaa Waltti GTFS-RT -syötteestä (`data.waltti.fi`) pysäkillesi tulossa olevat tai valitsemiesi linjojen bussit kartalle linjanumerolla ja määränpäällä varustettuna.
* **Jälkikäteinen muokkaus (`Options Flow`):** Voit muokata sekä yhteisiä API-avaimia että jokaisen pysäkin lähtöjen määrää, linjasuodatusta, kävelyaikaa ja karttaseurantaa suoraan **Määritä**-painikkeesta.

## Tarvittavat API-avaimet

1. **Digitransit API-avain (pakollinen):** Rekisteröidy osoitteessa [portal-api.digitransit.fi](https://portal-api.digitransit.fi/) ja tilaa ilmainen *Digitransit APIs* -paketti.
2. **Waltti Client ID & Client Secret (valinnainen, bussien karttaseurantaan):** Luo tunnukset osoitteessa [opendata.waltti.fi](https://opendata.waltti.fi/) (*Hallinta-API* → *Rekisteröi uusi*). Tuetut kaupungit: Jyväskylä (Linkki), Tampere (Nysse), Lahti (LSL), Joensuu (JOJO) ja Oulu (OSL).

## Asennus

### HACS (suositeltu)
1. Klikkaa yllä olevaa **Open your Home Assistant instance and open a repository inside the Home Assistant Community Store** -painiketta (tai lisää HACSissa mukautettu tietovarasto `https://github.com/SnowyCrunchybar/ha-joukkoliikenne` luokalla **Integration**).
2. Lataa **Joukkoliikenne** ja käynnistä Home Assistant uudelleen.

### Manuaalinen asennus
Kopioi kansio `custom_components/joukkoliikenne` Home Assistantin `config/custom_components/`-hakemistoon ja käynnistä Home Assistant uudelleen.

## Käyttöönotto

1. Siirry kohtaan **Asetukset → Laitteet ja palvelut → Lisää integraatio → Joukkoliikenne**.
2. **Vaihe 1:** Syötä Digitransit API-avain, valitse liikennealue ja halutessasi Waltti-kaupunki sekä Waltti Client ID / Secret -tunnukset.
3. **Vaihe 2:** Klikkaa **Lisää palvelu / Lisää integraatio → Joukkoliikenne** uudestaan hakeaksesi ja lisätäksesi haluamasi pysäkit.
