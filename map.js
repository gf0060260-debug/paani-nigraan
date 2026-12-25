/* Leaflet map dashboard logic for Paani Nigraan */
(function () {
  const { t, initLangToggle, escapeHtml, getOrCreateUserId, showToast } = window.PN;

  const AREA_COORDS = {
    "Gulshan-e-Iqbal": [24.918, 67.0971],
    "Gulistan-e-Johar": [24.9207, 67.1342],
    Clifton: [24.8138, 67.03],
    DHA: [24.8045, 67.0645],
    "North Nazimabad": [24.9372, 67.0422],
    Nazimabad: [24.9107, 67.0311],
    Saddar: [24.8591, 67.0247],
    PECHS: [24.8719, 67.0595],
    Bahadurabad: [24.8824, 67.0694],
    Korangi: [24.8355, 67.1319],
    Malir: [24.8934, 67.1947],
    "Shahrah-e-Faisal": [24.8673, 67.0811],
    Lyari: [24.8679, 66.9949],
    "Federal B Area": [24.9317, 67.0715],
    "Orangi Town": [24.9462, 66.9885],
    "Tariq Road": [24.8732, 67.0566],
    "Defence View": [24.8364, 67.0772],
    Karsaz: [24.8788, 67.0882],
  };

  const state = {
    type: "all",
    status: "all",
    search: "",
    simulateHeavyRain: false,
    incidents: [],
    selectedId: null,
    pickingLocation: false,
    floodWarning: null,
  };

  let map;
  let markerLayer;
  let riskCircleLayer;
  let markersById = {};
  let searchTimer = null;

  function initMap() {
    map = L.map("map", { zoomControl: true }).setView([24.875, 67.07], 12);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      maxZoom: 19,
    }).addTo(map);

    riskCircleLayer = L.layerGroup().addTo(map);
    markerLayer = L.layerGroup().addTo(map);

    map.on("click", (evt) => {
      if (!state.pickingLocation) return;
      const lat = evt.latlng.lat.toFixed(5);
      const lon = evt.latlng.lng.toFixed(5);
      document.getElementById("report-lat").value = lat;
      document.getElementById("report-lon").value = lon;
      stopMapPick();
      document.getElementById("report-modal").hidden = false;
      showToast(`Location picked: ${lat}, ${lon}`, "success");
    });
  }

  function startMapPick() {
    state.pickingLocation = true;
    document.getElementById("report-modal").hidden = true;
    document.getElementById("map-pick-banner").hidden = false;
    map.getContainer().style.cursor = "crosshair";
  }

  function stopMapPick() {
    state.pickingLocation = false;
    document.getElementById("map-pick-banner").hidden = true;
    map.getContainer().style.cursor = "";
  }

  function typeLabel(type) {
    return t(`type_${type}`);
  }

  function statusLabel(status) {
    return t(`status_${status}`);
  }

  function formatAge(hours) {
    if (hours < 1) return `${Math.max(1, Math.round(hours * 60))}m`;
    if (hours < 48) return `${hours.toFixed(hours < 10 ? 1 : 0)}h`;
    return `${(hours / 24).toFixed(1)}d`;
  }

  function shortUser(raw) {
    const str = String(raw || "user");
    if (str.length <= 12) return str;
    return `${str.slice(0, 6)}…${str.slice(-4)}`;
  }

  async function fetchWeather() {
    const url = `/api/flood-warning?simulate_heavy_rain=${state.simulateHeavyRain}`;
    try {
      const res = await fetch(url);
      if (!res.ok) throw new Error("Weather API failed");
      const data = await res.json();
      state.floodWarning = data;
      renderWeatherBar(data);
    } catch (_err) {
      document.getElementById("weather-headline").textContent =
        "Weather status unavailable — showing reports normally.";
    }
  }

  function renderWeatherBar(data) {
    const bar = document.getElementById("weather-bar");
    bar.classList.remove("risk-high", "risk-moderate");
    if (data.risk_level === "high") bar.classList.add("risk-high");
    else if (data.risk_level === "moderate") bar.classList.add("risk-moderate");

    const mode = window.PN.getMode();
    const headlineText =
      mode === "ru"
        ? data.headline_ru
        : mode === "en"
          ? data.headline_en
          : `${data.headline_en} (${data.headline_ru})`;

    const riskBadge = data.heavy_rain
      ? `<span class="badge badge-risk">${escapeHtml(t("high_risk"))}</span>`
      : "";
    const simBadge = data.is_simulated
      ? `<span class="badge badge-sample">SIMULATED DEMO</span>`
      : data.is_live
        ? `<span class="badge badge-resolved">LIVE</span>`
        : `<span class="badge badge-sample">FALLBACK</span>`;

    document.getElementById("weather-headline").innerHTML =
      `${escapeHtml(headlineText)} ${riskBadge} ${simBadge}`;

    const zonesText =
      data.high_risk_zones && data.high_risk_zones.length
        ? ` · ${data.high_risk_zones.length} flood-risk zone(s) highlighted`
        : "";
    document.getElementById("weather-metrics").textContent =
      `Open-Meteo · Next 24h: ${data.rain_next_24h_mm} mm · Peak: ${data.max_hourly_mm} mm/h · Prob: ${data.max_probability_pct}%${zonesText}`;

    const simBtn = document.getElementById("sim-rain-btn");
    simBtn.classList.toggle("active", state.simulateHeavyRain);
    simBtn.setAttribute("data-active", String(state.simulateHeavyRain));
    simBtn.innerHTML = escapeHtml(
      state.simulateHeavyRain ? t("exit_preview_rain") : t("preview_rain")
    );
  }

  async function fetchIncidents() {
    const params = new URLSearchParams({
      type: state.type,
      status: state.status,
      simulate_heavy_rain: String(state.simulateHeavyRain),
    });
    if (state.search.trim()) params.set("search", state.search.trim());

    try {
      const res = await fetch(`/api/incidents?${params.toString()}`);
      if (!res.ok) throw new Error("Failed to load incidents");
      state.incidents = await res.json();
      renderIncidents();
      renderMarkers();
    } catch (_err) {
      document.getElementById("incident-list").innerHTML =
        `<div class="empty-state">Could not load incidents. Please refresh.</div>`;
    }
  }

  async function refreshAll() {
    await fetchWeather();
    await fetchIncidents();
  }

  function renderIncidents() {
    const listEl = document.getElementById("incident-list");
    const countEl = document.getElementById("list-count");
    countEl.textContent = `${t("priority_list")} (${state.incidents.length})`;

    const sampleCount = state.incidents.filter((i) => i.is_sample).length;
    const ribbon = document.getElementById("sample-ribbon");
    ribbon.hidden = sampleCount === 0;
    ribbon.textContent = `${sampleCount} ${t("sample_data")}`;

    if (!state.incidents.length) {
      listEl.innerHTML = `<div class="empty-state">No incidents match these filters.</div>`;
      return;
    }

    listEl.innerHTML = state.incidents
      .map((item, idx) => {
        const selectedClass = item.id === state.selectedId ? "selected" : "";
        const riskClass = item.high_risk ? "high-risk-card" : "";
        const sampleBadge = item.is_sample
          ? `<span class="badge badge-sample">${escapeHtml(t("sample_data"))}</span>`
          : "";
        const riskBadge = item.high_risk
          ? `<span class="badge badge-risk">${escapeHtml(t("high_risk"))}</span>`
          : "";
        const noteText = item.latest_note ? escapeHtml(item.latest_note) : "No note attached.";
        const resChip =
          item.resolved_yes_count + item.resolved_no_count > 0
            ? `<span>✓ ${item.resolved_yes_count} · ✗ ${item.resolved_no_count}</span>`
            : "";

        return `
          <button type="button" class="incident-card ${selectedClass} ${riskClass}" data-id="${item.id}" id="incident-card-${item.id}">
            <div class="card-top">
              <div class="card-title-wrap">
                <span class="card-rank">#${idx + 1}</span>
                <span class="card-area">${escapeHtml(item.area_name)}</span>
              </div>
              <span class="card-score" title="Priority = confirmations × 10 + age_hours × 0.5">P ${item.priority_score}</span>
            </div>
            <div class="badges-row">
              <span class="badge badge-${item.incident_type}">${escapeHtml(typeLabel(item.incident_type))}</span>
              <span class="badge badge-${item.status}">${escapeHtml(statusLabel(item.status))}</span>
              ${riskBadge}
              ${sampleBadge}
            </div>
            <p class="card-note">${noteText}</p>
            <div class="card-meta">
              <span><strong>${item.confirmations_count}</strong> ${escapeHtml(t("confirmations"))} · ${formatAge(item.age_hours)}</span>
              ${resChip}
            </div>
          </button>
        `;
      })
      .join("");

    listEl.querySelectorAll(".incident-card").forEach((card) => {
      card.addEventListener("click", () => {
        const id = Number(card.getAttribute("data-id"));
        focusIncident(id);
      });
    });
  }

  function renderMarkers() {
    markerLayer.clearLayers();
    riskCircleLayer.clearLayers();
    markersById = {};

    // Highlight all past flooding zones when heavy rain warning is active
    if (state.floodWarning && state.floodWarning.heavy_rain) {
      (state.floodWarning.high_risk_zones || []).forEach((zone) => {
        L.circle([zone.lat, zone.lon], {
          radius: 520,
          color: "#dc2626",
          weight: 2,
          dashArray: "6 5",
          fillColor: "#ef4444",
          fillOpacity: 0.14,
        })
          .bindTooltip(`${zone.area_name} — ${t("high_risk")}`, { direction: "top" })
          .addTo(riskCircleLayer);
      });
    }

    state.incidents.forEach((item) => {
      const colorClass =
        item.status === "resolved" && !item.high_risk
          ? "pn-marker-resolved"
          : `pn-marker-${item.incident_type}`;
      const riskClass = item.high_risk ? "pn-marker-high-risk" : "";
      const icon = L.divIcon({
        className: "",
        html: `<div class="pn-marker ${colorClass} ${riskClass}" aria-label="${escapeHtml(item.area_name)}">${item.confirmations_count}</div>`,
        iconSize: [30, 30],
        iconAnchor: [15, 15],
        popupAnchor: [0, -16],
      });

      const marker = L.marker([item.lat, item.lon], { icon }).addTo(markerLayer);
      const sampleLine = item.is_sample
        ? `<span class="badge badge-sample">${escapeHtml(t("sample_data"))}</span>`
        : "";
      const riskLine = item.high_risk
        ? `<span class="badge badge-risk">${escapeHtml(t("high_risk"))}</span>`
        : "";
      const popupHtml = `
        <div class="popup-title">${escapeHtml(item.area_name)} (#${item.id})</div>
        <div class="badges-row" style="margin-bottom:6px;">
          <span class="badge badge-${item.incident_type}">${escapeHtml(typeLabel(item.incident_type))}</span>
          <span class="badge badge-${item.status}">${escapeHtml(statusLabel(item.status))}</span>
          ${riskLine}
          ${sampleLine}
        </div>
        <div class="popup-note">${escapeHtml(item.latest_note || "No note")}</div>
        <div style="font-size:0.74rem;color:#435c66;margin-bottom:8px;">
          <strong>${item.confirmations_count}</strong> unique users · Priority <strong>${item.priority_score}</strong>
        </div>
        <button type="button" class="btn btn-primary btn-sm" style="width:100%;" data-open-detail="${item.id}">
          View Details &amp; Actions
        </button>
      `;
      marker.bindPopup(popupHtml);
      marker.on("popupopen", () => {
        const btn = document.querySelector(`[data-open-detail="${item.id}"]`);
        if (btn) btn.addEventListener("click", () => openIncidentDetail(item.id));
      });
      markersById[item.id] = marker;
    });
  }

  function focusIncident(id) {
    state.selectedId = id;
    renderIncidents();
    const marker = markersById[id];
    const item = state.incidents.find((i) => i.id === id);
    if (item && map) {
      map.flyTo([item.lat, item.lon], Math.max(map.getZoom(), 14), { duration: 0.45 });
    }
    if (marker) marker.openPopup();
    openIncidentDetail(id);
  }

  function nextAllowedStatus(current) {
    if (current === "open") return "in_progress";
    if (current === "in_progress") return "resolved";
    return null;
  }

  async function openIncidentDetail(id) {
    state.selectedId = id;
    const modal = document.getElementById("detail-modal");
    const body = document.getElementById("detail-body");
    modal.hidden = false;
    document.getElementById("detail-title").textContent = `Incident #${id}`;
    document.getElementById("detail-subtitle").textContent = "Loading details...";
    body.innerHTML = `<div class="empty-state">Loading...</div>`;

    try {
      const res = await fetch(
        `/api/incidents/${id}?simulate_heavy_rain=${state.simulateHeavyRain}`
      );
      if (!res.ok) throw new Error("Incident not found");
      const detail = await res.json();
      renderDetailModal(detail);
    } catch (_err) {
      body.innerHTML = `<div class="inline-feedback error">Could not load incident details.</div>`;
    }
  }

  function renderDetailModal(detail) {
    document.getElementById("detail-title").textContent =
      `${detail.area_name} · #${detail.id}`;
    document.getElementById("detail-subtitle").textContent =
      `${detail.lat.toFixed(5)}, ${detail.lon.toFixed(5)} · Opened ${formatAge(detail.age_hours)} ago`;

    const order = ["open", "in_progress", "resolved"];
    const curIdx = order.indexOf(detail.status);
    const stepperHtml = order
      .map((st, i) => {
        const cls = i < curIdx ? "done" : i === curIdx ? "current" : "";
        return `<div class="step-pill ${cls}">${escapeHtml(statusLabel(st))}</div>`;
      })
      .join("");

    const sampleBadge = detail.is_sample
      ? `<span class="badge badge-sample">${escapeHtml(t("sample_data"))}</span>`
      : "";
    const riskBadge = detail.high_risk
      ? `<span class="badge badge-risk">${escapeHtml(t("high_risk"))}</span>`
      : "";

    const adminNoteBlock = detail.admin_note
      ? `<div class="inline-feedback success">Admin note: ${escapeHtml(detail.admin_note)}</div>`
      : "";

    const nextStatus = nextAllowedStatus(detail.status);
    const adminSectionHtml = nextStatus
      ? `
        <form id="admin-status-form" style="display:flex;flex-direction:column;gap:8px;">
          <input type="password" id="admin-password-input" class="form-control" placeholder="Admin password (.env)" required autocomplete="current-password">
          <input type="text" id="admin-note-input" class="form-control" placeholder="Optional note (e.g. Crew dispatched)" maxlength="300">
          <div id="admin-feedback" hidden></div>
          <button type="submit" class="btn btn-primary btn-sm" id="admin-status-submit">
            Move to ${escapeHtml(statusLabel(nextStatus))}
          </button>
        </form>
      `
      : `<div class="form-hint">This incident is already Resolved / Hal ho chuka hai.</div>`;

    const reportsHtml = (detail.reports || [])
      .map((r) => {
        const photo = r.photo_url
          ? `<img class="report-photo" src="${escapeHtml(r.photo_url)}" alt="Incident report photo">`
          : "";
        return `
          <div class="timeline-item">
            <div class="timeline-meta">
              <span>${escapeHtml(shortUser(r.reporter_id))} · ${escapeHtml(r.source)}</span>
              <span>${escapeHtml(r.created_at.slice(0, 16).replace("T", " "))} UTC</span>
            </div>
            <div>${escapeHtml(r.note || "Location submitted without note.")}</div>
            ${photo}
          </div>
        `;
      })
      .join("");

    const body = document.getElementById("detail-body");
    body.innerHTML = `
      <div class="badges-row">
        <span class="badge badge-${detail.incident_type}">${escapeHtml(typeLabel(detail.incident_type))}</span>
        <span class="badge badge-${detail.status}">${escapeHtml(statusLabel(detail.status))}</span>
        ${riskBadge}
        ${sampleBadge}
      </div>

      <div class="stepper">${stepperHtml}</div>

      <div class="stats-mini">
        <div class="stat-box">
          <div class="stat-val">${detail.confirmations_count}</div>
          <div class="stat-lbl">Unique Users</div>
        </div>
        <div class="stat-box">
          <div class="stat-val">${detail.priority_score}</div>
          <div class="stat-lbl">Priority Score</div>
        </div>
        <div class="stat-box">
          <div class="stat-val">${detail.resolved_yes_count} / ${detail.resolved_no_count}</div>
          <div class="stat-lbl">Fixed? Yes / No</div>
        </div>
      </div>

      ${adminNoteBlock}

      <div class="detail-section">
        <h3 class="section-heading">
          <span>${escapeHtml(t("nearby_confirm_heading"))}</span>
          <span class="form-hint">Within 500 m</span>
        </h3>
        <div class="confirm-actions">
          <button type="button" class="btn btn-success btn-sm" id="confirm-yes-btn">
            ✓ ${escapeHtml(t("confirm_resolved"))}
          </button>
          <button type="button" class="btn btn-danger btn-sm" id="confirm-no-btn">
            ✗ ${escapeHtml(t("still_issue"))}
          </button>
        </div>
        <label class="form-hint" style="display:flex;align-items:center;gap:6px;cursor:pointer;">
          <input type="checkbox" id="use-incident-pin-check" checked>
          Use incident pin for demo (uncheck to use real device GPS)
        </label>
        <div id="confirm-feedback" hidden></div>
      </div>

      <div class="detail-section">
        <h3 class="section-heading">${escapeHtml(t("admin_heading"))}</h3>
        ${adminSectionHtml}
      </div>

      <div class="detail-section">
        <h3 class="section-heading">
          <span>${escapeHtml(t("reports_timeline"))} (${detail.total_reports_count})</span>
        </h3>
        <div class="timeline-list">${reportsHtml}</div>
      </div>
    `;

    const submitConfirm = async (confirmedResolved) => {
      const fb = document.getElementById("confirm-feedback");
      fb.hidden = false;
      fb.className = "inline-feedback";
      fb.textContent = "Submitting confirmation...";

      const usePin = document.getElementById("use-incident-pin-check").checked;
      let lat = detail.lat;
      let lon = detail.lon;

      if (!usePin && navigator.geolocation) {
        try {
          const pos = await new Promise((resolve, reject) =>
            navigator.geolocation.getCurrentPosition(resolve, reject, { timeout: 6000 })
          );
          lat = pos.coords.latitude;
          lon = pos.coords.longitude;
        } catch (_err) {
          fb.className = "inline-feedback error";
          fb.textContent = "GPS permission unavailable. Enable demo pin checkbox to test.";
          return;
        }
      }

      try {
        const res = await fetch(`/api/incidents/${detail.id}/confirm-resolution`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            user_id: getOrCreateUserId("web"),
            lat,
            lon,
            confirmed_resolved: confirmedResolved,
          }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Confirmation failed");
        fb.className = "inline-feedback success";
        fb.textContent = data.message;
        showToast(data.message, "success");
        await fetchIncidents();
        const refreshed = await fetch(
          `/api/incidents/${detail.id}?simulate_heavy_rain=${state.simulateHeavyRain}`
        );
        if (refreshed.ok) renderDetailModal(await refreshed.json());
      } catch (err) {
        fb.className = "inline-feedback error";
        fb.textContent = err.message;
      }
    };

    document.getElementById("confirm-yes-btn").addEventListener("click", () => submitConfirm(true));
    document.getElementById("confirm-no-btn").addEventListener("click", () => submitConfirm(false));

    const adminForm = document.getElementById("admin-status-form");
    if (adminForm && nextStatus) {
      adminForm.addEventListener("submit", async (evt) => {
        evt.preventDefault();
        const pw = document.getElementById("admin-password-input").value;
        const note = document.getElementById("admin-note-input").value.trim();
        const fb = document.getElementById("admin-feedback");
        fb.hidden = true;

        try {
          const res = await fetch(`/api/incidents/${detail.id}/status`, {
            method: "PATCH",
            headers: {
              "Content-Type": "application/json",
              "X-Admin-Password": pw,
            },
            body: JSON.stringify({ status: nextStatus, note: note || null }),
          });
          const data = await res.json();
          if (!res.ok) throw new Error(data.detail || "Status update failed");
          showToast(`Incident #${detail.id} moved to ${statusLabel(nextStatus)}`, "success");
          renderDetailModal(data);
          await fetchIncidents();
        } catch (err) {
          fb.hidden = false;
          fb.className = "inline-feedback error";
          fb.textContent = err.message;
        }
      });
    }
  }

  function initReportModal() {
    const areaSelect = document.getElementById("report-area");
    areaSelect.innerHTML = Object.keys(AREA_COORDS)
      .sort()
      .map((name) => `<option value="${escapeHtml(name)}">${escapeHtml(name)}</option>`)
      .join("");
    areaSelect.value = "Gulshan-e-Iqbal";
    areaSelect.addEventListener("change", () => {
      const coords = AREA_COORDS[areaSelect.value];
      if (coords) {
        document.getElementById("report-lat").value = coords[0].toFixed(4);
        document.getElementById("report-lon").value = coords[1].toFixed(4);
      }
    });

    document.getElementById("report-reporter-id").value = getOrCreateUserId("web");

    document.getElementById("open-report-btn").addEventListener("click", () => {
      document.getElementById("report-feedback").hidden = true;
      document.getElementById("report-modal").hidden = false;
    });
    document.getElementById("report-close-btn").addEventListener("click", () => {
      document.getElementById("report-modal").hidden = true;
    });
    document.getElementById("pick-on-map-btn").addEventListener("click", startMapPick);
    document.getElementById("cancel-pick-btn").addEventListener("click", () => {
      stopMapPick();
      document.getElementById("report-modal").hidden = false;
    });
    document.getElementById("use-gps-btn").addEventListener("click", () => {
      if (!navigator.geolocation) {
        showToast("Geolocation not supported in this browser.", "error");
        return;
      }
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          document.getElementById("report-lat").value = pos.coords.latitude.toFixed(5);
          document.getElementById("report-lon").value = pos.coords.longitude.toFixed(5);
          showToast("GPS coordinates updated.", "success");
        },
        () => showToast("Could not read GPS location.", "error"),
        { timeout: 6000 }
      );
    });

    document.getElementById("report-form").addEventListener("submit", async (evt) => {
      evt.preventDefault();
      const submitBtn = document.getElementById("report-submit-btn");
      const fb = document.getElementById("report-feedback");
      submitBtn.disabled = true;
      fb.hidden = true;

      try {
        const payload = {
          incident_type: document.getElementById("report-type").value,
          lat: Number(document.getElementById("report-lat").value),
          lon: Number(document.getElementById("report-lon").value),
          area_name: document.getElementById("report-area").value,
          note: document.getElementById("report-note").value.trim() || null,
          reporter_id:
            document.getElementById("report-reporter-id").value.trim() || getOrCreateUserId("web"),
          source: "web",
        };
        const res = await fetch("/api/reports", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Failed to submit report");

        const fileInput = document.getElementById("report-photo");
        if (fileInput.files && fileInput.files[0]) {
          const fd = new FormData();
          fd.append("file", fileInput.files[0]);
          const pRes = await fetch(data.photo_upload_url, { method: "POST", body: fd });
          if (!pRes.ok) {
            const pErr = await pRes.json().catch(() => ({}));
            showToast(pErr.detail || "Report saved, but photo upload failed.", "error");
          }
        }

        fb.hidden = false;
        fb.className = "inline-feedback success";
        fb.textContent = `${data.message} (Unique users: ${data.confirmations_count})`;
        showToast(data.message, "success");
        document.getElementById("report-note").value = "";
        fileInput.value = "";
        await fetchIncidents();
        const inc = state.incidents.find((i) => i.id === data.incident_id);
        if (inc) map.flyTo([inc.lat, inc.lon], 14, { duration: 0.45 });
      } catch (err) {
        fb.hidden = false;
        fb.className = "inline-feedback error";
        fb.textContent = err.message;
      } finally {
        submitBtn.disabled = false;
      }
    });
  }

  function bindFilters() {
    document.querySelectorAll("#type-filters .chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        document.querySelectorAll("#type-filters .chip").forEach((c) => c.classList.remove("active"));
        chip.classList.add("active");
        state.type = chip.getAttribute("data-type");
        fetchIncidents();
      });
    });

    document.querySelectorAll("#status-filters .chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        document.querySelectorAll("#status-filters .chip").forEach((c) => c.classList.remove("active"));
        chip.classList.add("active");
        state.status = chip.getAttribute("data-status");
        fetchIncidents();
      });
    });

    document.getElementById("search-input").addEventListener("input", (evt) => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => {
        state.search = evt.target.value;
        fetchIncidents();
      }, 220);
    });

    document.getElementById("sim-rain-btn").addEventListener("click", () => {
      state.simulateHeavyRain = !state.simulateHeavyRain;
      refreshAll();
    });

    document.getElementById("detail-close-btn").addEventListener("click", () => {
      document.getElementById("detail-modal").hidden = true;
    });

    ["detail-modal", "report-modal"].forEach((id) => {
      document.getElementById(id).addEventListener("click", (evt) => {
        if (evt.target.id === id) evt.target.hidden = true;
      });
    });

    document.addEventListener("keydown", (evt) => {
      if (evt.key === "Escape") {
        document.getElementById("detail-modal").hidden = true;
        document.getElementById("report-modal").hidden = true;
        if (state.pickingLocation) stopMapPick();
      }
    });

    document.addEventListener("pn:langchange", () => {
      if (state.floodWarning) renderWeatherBar(state.floodWarning);
      renderIncidents();
      renderMarkers();
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    initLangToggle();
    initMap();
    initReportModal();
    bindFilters();
    refreshAll();
  });
})();
