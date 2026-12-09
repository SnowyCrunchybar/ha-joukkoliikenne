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
    this._vehicles = [];
    this._pollTimer = null;
    this._fetching = false;
  }

  connectedCallback() {
    this._startPolling();
  }

  disconnectedCallback() {
    if (this._pollTimer) {
      clearInterval(this._pollTimer);
      this._pollTimer = null;
    }
  }

  setConfig(config) {
    this._config = config || {};
    this._renderShell();
  }

  set hass(hass) {
    const firstSet = !this._hass && !!hass;
    this._hass = hass;
    this._updateButtons();
    if (firstSet) {
      this._fetchVehicles();
      this._startPolling();
    }
  }

  _startPolling() {
    if (this._pollTimer) return;
    this._pollTimer = setInterval(() => this._fetchVehicles(), 10000);
  }

  async _fetchVehicles() {
    if (!this._hass || this._fetching) return;
    this._fetching = true;
    try {
      const res = await this._hass.callWS({ type: "joukkoliikenne/vehicles" });
      if (res && Array.isArray(res.vehicles)) {
        this._vehicles = res.vehicles;
        this._updateMarkers();
      }
    } catch (err) {
      // Ignore transient WS errors
    } finally {
      this._fetching = false;
    }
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
          <button class="filter-pill" data-filter="long_distance"><img src="/joukkoliikenne_static/train.svg" alt=""/>Kaukojuna</button>
          <button class="filter-pill" data-filter="commuter"><img src="/joukkoliikenne_static/train.svg" alt=""/>Lähijuna</button>
          <button class="filter-pill" data-filter="bus"><img src="/joukkoliikenne_static/bus.svg" alt=""/>Bussit</button>
          <button class="filter-pill" data-filter="subway"><img src="/joukkoliikenne_static/subway.svg" alt=""/>Metrot</button>
          <button class="filter-pill" data-filter="tram"><img src="/joukkoliikenne_static/tram.svg" alt=""/>Ratikat</button>
          <button class="filter-pill" data-filter="ferry"><img src="/joukkoliikenne_static/ferry.svg" alt=""/>Lautat</button>
          <button class="filter-pill" data-filter="other_cargo"><img src="/joukkoliikenne_static/cargo.svg" alt=""/>Tavarajunat / muu kalusto</button>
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
      </div>
    `;

    this.shadowRoot.querySelectorAll(".filter-pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        this._activeFilter = btn.getAttribute("data-filter") || "all";
        this._updateButtons();
        this._updateMarkers();
      });
    });

    const citySel = this.shadowRoot.getElementById("city-select");
    if (citySel) {
      citySel.addEventListener("change", (ev) => {
        this._selectedCity = ev.target.value || "all_cities";
        if (this._map) {
          const centers = {
            "Föli": [60.4518, 22.2666, 11],
            "HSL": [60.1699, 24.9384, 11],
            "Jyväskylä": [62.2426, 25.7473, 11],
            "Tampere": [61.4978, 23.7610, 11],
            "Lahti": [60.9827, 25.6612, 11],
            "Joensuu": [62.6010, 29.7636, 11],
            "Oulu": [65.0121, 25.4651, 11],
          };
          const target = centers[this._selectedCity];
          if (target) {
            this._map.setView([target[0], target[1]], target[2]);
          }
        }
        this._updateMarkers();
      });
    }

    this._ensureLeaflet();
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
    this._fetchVehicles();
  }

  _matchesFilter(veh) {
    const mode = veh.mode || "bus";
    const category = veh.category || "";
    const area = veh.area || "";

    const isCargoOrOther =
      mode === "cargo" ||
      mode === "other" ||
      category === "Cargo" ||
      category === "Other";

    if (this._selectedCity !== "all_cities") {
      const cityLower = this._selectedCity.toLowerCase();
      if (["bus", "tram", "subway", "ferry"].includes(mode) && !area.toLowerCase().includes(cityLower)) {
        return false;
      }
    }

    if (this._activeFilter === "all") {
      return !isCargoOrOther;
    }
    if (this._activeFilter === "other_cargo") {
      return isCargoOrOther;
    }
    if (isCargoOrOther) {
      return false;
    }
    if (this._activeFilter === "long_distance") {
      return mode === "train" && category === "Long-distance";
    }
    if (this._activeFilter === "commuter") {
      return mode === "train" && category === "Commuter";
    }
    return mode === this._activeFilter;
  }

  _makeIcon(pic) {
    return window.L.divIcon({
      className: "jk-custom-marker",
      html: `<img src="${pic}" style="width:26px;height:26px;display:block;filter:drop-shadow(0 2px 4px rgba(0,0,0,0.6));"/>`,
      iconSize: [26, 26],
      iconAnchor: [13, 13],
    });
  }

  _updateMarkers() {
    if (!this._leafletReady || !this._map || !this._markersLayer) return;

    const visibleIds = new Set();
    let count = 0;

    this._vehicles.forEach((veh) => {
      if (!veh || typeof veh.latitude !== "number" || typeof veh.longitude !== "number") return;
      if (!this._matchesFilter(veh)) return;

      const id = veh.uid || veh.id;
      visibleIds.add(id);
      count += 1;

      const mode = veh.mode || "bus";
      const iconName = (mode === "cargo" || mode === "other") ? "cargo" : mode;
      const pic = `/joukkoliikenne_static/${iconName}.svg`;
      const title = veh.display_title || id;
      const speedText = veh.speed_kmh != null ? `${veh.speed_kmh} km/h` : "";
      const areaText = veh.area || "";
      const popupHtml = `<strong>${title}</strong><br/>${areaText}${speedText ? " • " + speedText : ""}`;

      const existing = this._markersById.get(id);
      if (existing) {
        existing.marker.setLatLng([veh.latitude, veh.longitude]);
        if (existing.pic !== pic) {
          existing.marker.setIcon(this._makeIcon(pic));
          existing.pic = pic;
        }
        if (existing.popupHtml !== popupHtml) {
          existing.marker.setPopupContent(popupHtml);
          existing.popupHtml = popupHtml;
        }
      } else {
        const marker = window.L.marker([veh.latitude, veh.longitude], {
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
