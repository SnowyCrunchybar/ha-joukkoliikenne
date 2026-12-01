class JoukkoliikenneMapCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._hass = null;
    this._config = {};
    this._activeFilter = "all";
    this._selectedCity = "all_cities";
    this._map = null;
    this._markersLayer = null;
    this._markersById = new Map();
    this._leafletReady = false;
  }

  setConfig(config) {
    this._config = config || {};
    this._renderShell();
  }

  set hass(hass) {
    this._hass = hass;
    this._updateButtons();
    this._updateMarkers();
  }

  _renderShell() {
    this.shadowRoot.innerHTML = `
      <style>
        :host {
          display: block;
          width: 100%;
          height: 100%;
          min-height: calc(100vh - 64px);
          position: relative;
          font-family: var(--primary-font-family, sans-serif);
        }
        #map-wrap {
          position: relative;
          width: 100%;
          height: 100%;
          min-height: calc(100vh - 64px);
          background: #141821;
          overflow: hidden;
        }
        #map {
          width: 100%;
          height: 100%;
          min-height: calc(100vh - 64px);
          z-index: 1;
        }
        .overlay-bar {
          position: absolute;
          top: 12px;
          left: 12px;
          right: 12px;
          z-index: 500;
          display: flex;
          flex-wrap: wrap;
          gap: 8px;
          align-items: center;
          pointer-events: none;
        }
        .filter-pill {
          pointer-events: auto;
          display: inline-flex;
          align-items: center;
          gap: 6px;
          padding: 8px 13px;
          border-radius: 999px;
          border: 1px solid rgba(255,255,255,0.22);
          background: rgba(24, 28, 36, 0.88);
          color: #ffffff;
          font-size: 13px;
          font-weight: 600;
          cursor: pointer;
          backdrop-filter: blur(8px);
          box-shadow: 0 4px 14px rgba(0,0,0,0.35);
          transition: transform 0.12s ease, background 0.15s ease, border-color 0.15s ease;
        }
        .filter-pill:hover {
          transform: translateY(-1px);
          background: rgba(38, 44, 56, 0.96);
        }
        .filter-pill.active {
          background: #007AC9;
          border-color: #60b8f0;
          color: #ffffff;
        }
        .filter-pill img {
          width: 18px;
          height: 18px;
          border-radius: 50%;
        }
        .area-select {
          pointer-events: auto;
          padding: 8px 12px;
          border-radius: 999px;
          border: 1px solid rgba(255,255,255,0.22);
          background: rgba(24, 28, 36, 0.9);
          color: #ffffff;
          font-size: 13px;
          font-weight: 600;
          cursor: pointer;
          backdrop-filter: blur(8px);
          box-shadow: 0 4px 14px rgba(0,0,0,0.35);
        }
        .footnote-badge {
          position: absolute;
          bottom: 14px;
          left: 12px;
          max-width: min(540px, calc(100% - 24px));
          z-index: 500;
          padding: 7px 12px;
          border-radius: 10px;
          background: rgba(20, 24, 32, 0.86);
          color: #d6dce6;
          font-size: 11.5px;
          line-height: 1.35;
          backdrop-filter: blur(6px);
          border: 1px solid rgba(255,255,255,0.14);
          pointer-events: none;
        }
        .count-badge {
          pointer-events: auto;
          margin-left: auto;
          padding: 7px 12px;
          border-radius: 999px;
          background: rgba(20, 24, 32, 0.88);
          color: #9ec5e8;
          font-size: 12px;
          font-weight: 600;
          backdrop-filter: blur(6px);
          border: 1px solid rgba(255,255,255,0.14);
        }
      </style>
      <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
      <div id="map-wrap">
        <div class="overlay-bar">
          <button class="filter-pill active" data-filter="all">Kaikki</button>
          <button class="filter-pill" data-filter="trains"><img src="/joukkoliikenne_static/train.svg" alt=""/>Junat</button>
          <button class="filter-pill" data-filter="bus"><img src="/joukkoliikenne_static/bus.svg" alt=""/>Bussit</button>
          <button class="filter-pill" data-filter="long_distance">Kaukojunat</button>
          <button class="filter-pill" data-filter="commuter">Lähijunat</button>
          <button class="filter-pill" data-filter="cargo"><img src="/joukkoliikenne_static/cargo.svg" alt=""/>Tavarajunat²</button>
          <select class="area-select" id="city-select" aria-label="Alue">
            <option value="all_cities">Kaikki alueet</option>
            <option value="Jyväskylä">Jyväskylä (Linkki)</option>
            <option value="Tampere">Tampere (Nysse)</option>
            <option value="Lahti">Lahti (LSL)</option>
            <option value="Joensuu">Joensuu (JOJO)</option>
            <option value="Oulu">Oulu (OSL)</option>
            <option value="Föli">Föli (Turku)</option>
            <option value="HSL">HSL (Helsinki)</option>
          </select>
          <span class="count-badge" id="vehicle-count">0 ajoneuvoa</span>
        </div>
        <div id="map"></div>
        <div class="footnote-badge">
          ² Tavarajunalla matkustaminen on kiellettyä, mutta jos jostain syystä tykkäät niitä kuvata tms., tämä täppä on sua varten.
        </div>
      </div>
    `;

    this.shadowRoot.querySelectorAll(".filter-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        this._activeFilter = btn.getAttribute("data-filter") || "all";
        this._syncSwitchStates();
        this._updateButtons();
        this._updateMarkers();
      });
    });

    const citySel = this.shadowRoot.getElementById("city-select");
    if (citySel) {
      citySel.addEventListener("change", (ev) => {
        this._selectedCity = ev.target.value || "all_cities";
        if (this._selectedCity === "Föli" && this._map) {
          this._map.setView([60.4518, 22.2666], 11);
        } else if (this._selectedCity === "HSL" && this._map) {
          this._map.setView([60.1699, 24.9384], 11);
        } else if (this._selectedCity === "Jyväskylä" && this._map) {
          this._map.setView([62.2426, 25.7473], 11);
        }
        this._updateMarkers();
      });
    }

    this._ensureLeaflet();
  }

  _syncSwitchStates() {
    if (!this._hass) return;
    const setSw = (entityId, turnOn) => {
      const st = this._hass.states[entityId];
      if (!st) return;
      const isOn = st.state === "on";
      if (isOn !== turnOn) {
        this._hass.callService("switch", turnOn ? "turn_on" : "turn_off", {
          entity_id: entityId,
        });
      }
    };

    if (this._activeFilter === "all") {
      setSw("switch.joukkoliikenne_kaukojunat", true);
      setSw("switch.joukkoliikenne_lahijunat", true);
      setSw("switch.joukkoliikenne_waltti_jyvaskyla", true);
    } else if (this._activeFilter === "trains") {
      setSw("switch.joukkoliikenne_kaukojunat", true);
      setSw("switch.joukkoliikenne_lahijunat", true);
    } else if (this._activeFilter === "bus") {
      setSw("switch.joukkoliikenne_waltti_jyvaskyla", true);
    } else if (this._activeFilter === "long_distance") {
      setSw("switch.joukkoliikenne_kaukojunat", true);
    } else if (this._activeFilter === "commuter") {
      setSw("switch.joukkoliikenne_lahijunat", true);
    } else if (this._activeFilter === "cargo") {
      setSw("switch.joukkoliikenne_matkustan_tavarajunalla_nayta_ne2", true);
    }
  }

  _updateButtons() {
    this.shadowRoot.querySelectorAll(".filter-pill").forEach((btn) => {
      const f = btn.getAttribute("data-filter");
      btn.classList.toggle("active", f === this._activeFilter);
    });
  }

  _ensureLeaflet() {
    if (window.L) {
      this._initMap();
      return;
    }
    if (!document.getElementById("leaflet-script-joukkoliikenne")) {
      const s = document.createElement("script");
      s.id = "leaflet-script-joukkoliikenne";
      s.src = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js";
      s.onload = () => this._initMap();
      document.head.appendChild(s);
    }
  }

  _initMap() {
    if (this._map || !window.L) return;
    const mapEl = this.shadowRoot.getElementById("map");
    if (!mapEl) return;
    const lat = this._config.lat || 62.2426;
    const lon = this._config.lon || 25.7473;
    const zoom = this._config.zoom || 7;

    this._map = window.L.map(mapEl, { zoomControl: true }).setView([lat, lon], zoom);
    window.L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
      {
        attribution: "Tiles &copy; Esri &mdash; Source: Esri, OpenStreetMap contributors",
        maxZoom: 19,
      }
    ).addTo(this._map);

    const tilePane = mapEl.querySelector(".leaflet-tile-pane");
    if (tilePane) {
      tilePane.style.filter =
        "invert(100%) hue-rotate(180deg) brightness(0.92) contrast(1.05)";
    }

    this._markersLayer = window.L.layerGroup().addTo(this._map);
    this._leafletReady = true;
    setTimeout(() => this._map && this._map.invalidateSize(), 150);
    this._updateMarkers();
  }

  _matchesFilter(attrs) {
    const mode = attrs.mode || "bus";
    const category = attrs.category || "";
    const area = attrs.area || "";

    if (this._selectedCity !== "all_cities") {
      const cityLower = this._selectedCity.toLowerCase();
      if (mode === "bus" && !area.toLowerCase().includes(cityLower)) {
        return false;
      }
      if (mode !== "bus" && this._activeFilter === "bus") {
        return false;
      }
    }

    if (this._activeFilter === "all") {
      return mode !== "cargo";
    }
    if (this._activeFilter === "trains") {
      return mode === "train" || category === "Commuter" || category === "Long-distance";
    }
    if (this._activeFilter === "bus") {
      return mode === "bus";
    }
    if (this._activeFilter === "long_distance") {
      return mode === "train" && category === "Long-distance";
    }
    if (this._activeFilter === "commuter") {
      return category === "Commuter" || (mode === "train" && category === "Commuter");
    }
    if (this._activeFilter === "cargo") {
      return mode === "cargo" || category === "Cargo";
    }
    return true;
  }

  _makeIcon(pic) {
    return window.L.divIcon({
      className: "jk-custom-marker",
      html: `<img src="${pic}" style="width:28px;height:28px;display:block;filter:drop-shadow(0 2px 4px rgba(0,0,0,0.6));"/>`,
      iconSize: [28, 28],
      iconAnchor: [14, 14],
    });
  }

  _updateMarkers() {
    if (!this._leafletReady || !this._map || !this._markersLayer || !this._hass) return;

    const visibleIds = new Set();
    let count = 0;

    Object.values(this._hass.states).forEach((st) => {
      if (!st || !st.entity_id) return;
      const isGeo = st.entity_id.startsWith("geo_location.");
      const isFav = st.entity_id.startsWith("device_tracker.joukkoliikenne_suosikki_");
      if (!isGeo && !isFav) return;

      const attrs = st.attributes || {};
      if (isGeo && attrs.source !== "joukkoliikenne") return;
      if (typeof attrs.latitude !== "number" || typeof attrs.longitude !== "number") return;
      if (!this._matchesFilter(attrs)) return;

      const id = st.entity_id;
      visibleIds.add(id);
      count += 1;

      const pic = attrs.entity_picture || "/joukkoliikenne_static/bus.svg";
      const title = st.attributes.friendly_name || id;
      const speedText = attrs.speed_kmh != null ? `${attrs.speed_kmh} km/h` : "";
      const areaText = attrs.area || "";
      const popupHtml = `<strong>${title}</strong><br/>${areaText}${speedText ? " • " + speedText : ""}`;

      const existing = this._markersById.get(id);
      if (existing) {
        existing.marker.setLatLng([attrs.latitude, attrs.longitude]);
        if (existing.pic !== pic) {
          existing.marker.setIcon(this._makeIcon(pic));
          existing.pic = pic;
        }
        if (existing.popupHtml !== popupHtml) {
          existing.marker.setPopupContent(popupHtml);
          existing.popupHtml = popupHtml;
        }
      } else {
        const marker = window.L.marker([attrs.latitude, attrs.longitude], {
          icon: this._makeIcon(pic),
        })
          .bindPopup(popupHtml)
          .addTo(this._markersLayer);
        this._markersById.set(id, { marker, pic, popupHtml });
      }
    });

    for (const [id, entry] of this._markersById.entries()) {
      if (!visibleIds.has(id)) {
        this._markersLayer.removeLayer(entry.marker);
        this._markersById.delete(id);
      }
    }

    const badge = this.shadowRoot.getElementById("vehicle-count");
    if (badge) {
      badge.textContent = `${count} ajoneuvoa`;
    }
  }
}

if (!customElements.get("joukkoliikenne-map-card")) {
  customElements.define("joukkoliikenne-map-card", JoukkoliikenneMapCard);
}
