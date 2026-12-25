/* Tanker rates & ratings page logic for Paani Nigraan */
(function () {
  const { t, initLangToggle, escapeHtml, getOrCreateUserId, showToast } = window.PN;

  let selectedRating = 4;
  let lastData = null;

  function renderStars(avg) {
    const rounded = Math.round(avg);
    return "★".repeat(Math.max(0, Math.min(5, rounded))) + "☆".repeat(Math.max(0, 5 - rounded));
  }

  function formatPkr(val) {
    return `Rs ${Math.round(val).toLocaleString("en-PK")}`;
  }

  function initStarPicker() {
    const buttons = document.querySelectorAll("#star-picker .star-btn");
    const sync = () => {
      buttons.forEach((btn) => {
        btn.classList.toggle("active", Number(btn.getAttribute("data-val")) <= selectedRating);
      });
    };
    buttons.forEach((btn) => {
      btn.addEventListener("click", () => {
        selectedRating = Number(btn.getAttribute("data-val"));
        sync();
      });
    });
    sync();
  }

  function populateAreaSelects(availableAreas) {
    const filterEl = document.getElementById("area-filter");
    const formEl = document.getElementById("tanker-area");
    const currentFilter = filterEl.value || "all";
    const currentForm = formEl.value;

    filterEl.innerHTML =
      `<option value="all">All Areas / Tamam Ilaqay</option>` +
      availableAreas
        .map((area) => `<option value="${escapeHtml(area)}">${escapeHtml(area)}</option>`)
        .join("");
    filterEl.value = currentFilter;

    if (!formEl.options.length) {
      formEl.innerHTML = availableAreas
        .map((area) => `<option value="${escapeHtml(area)}">${escapeHtml(area)}</option>`)
        .join("");
      formEl.value = availableAreas.includes("Gulshan-e-Iqbal")
        ? "Gulshan-e-Iqbal"
        : availableAreas[0] || "";
    } else if (currentForm) {
      formEl.value = currentForm;
    }
  }

  function renderData(data) {
    lastData = data;
    populateAreaSelects(data.available_areas || []);

    const areas = data.areas || [];
    const reports = data.reports || [];

    document.getElementById("kpi-areas").textContent = String(areas.length);
    document.getElementById("kpi-reports").textContent = String(reports.length);

    if (reports.length) {
      const avgPer1000 =
        reports.reduce((acc, r) => acc + r.price_per_1000_gal, 0) / reports.length;
      const avgRating = reports.reduce((acc, r) => acc + r.rating, 0) / reports.length;
      document.getElementById("kpi-avg-price").textContent = formatPkr(avgPer1000);
      document.getElementById("kpi-avg-rating").textContent = `${avgRating.toFixed(1)} ★`;
    } else {
      document.getElementById("kpi-avg-price").textContent = "--";
      document.getElementById("kpi-avg-rating").textContent = "--";
    }

    const areaGrid = document.getElementById("area-grid");
    if (!areas.length) {
      areaGrid.innerHTML = `<div class="empty-state">No tanker reports match this filter yet.</div>`;
    } else {
      areaGrid.innerHTML = areas
        .map((a) => {
          const sampleBadge = a.has_sample_data
            ? `<span class="badge badge-sample">${escapeHtml(t("sample_data"))}</span>`
            : "";
          return `
            <div class="area-card">
              <div class="area-card-head">
                <span class="area-name">${escapeHtml(a.area_name)}</span>
                <span class="stars" aria-label="${a.avg_rating} out of 5">${renderStars(a.avg_rating)}</span>
              </div>
              <div class="area-price">${formatPkr(a.avg_price_per_1000_gal)} <span style="font-size:0.72rem;font-weight:600;color:#68808a;">/ 1k gal</span></div>
              <div style="font-size:0.75rem;color:#435c66;">
                Range: ${formatPkr(a.min_price_per_1000_gal)} – ${formatPkr(a.max_price_per_1000_gal)} / 1k · <strong>${a.avg_rating}</strong>/5 (${a.reports_count})
              </div>
              <div class="badges-row">${sampleBadge}</div>
            </div>
          `;
        })
        .join("");
    }

    const tbody = document.getElementById("tanker-table-body");
    if (!reports.length) {
      tbody.innerHTML = `<tr><td colspan="5" class="empty-state">No submissions yet.</td></tr>`;
    } else {
      tbody.innerHTML = reports
        .map((r) => {
          const providerClass =
            r.provider_type === "kwsb_hydrant" ? "provider-kwsb" : "provider-private";
          const providerLabel =
            r.provider_type === "kwsb_hydrant" ? t("kwsb_hydrant") : t("private");
          const sampleBadge = r.is_sample
            ? `<span class="badge badge-sample">${escapeHtml(t("sample_data"))}</span>`
            : "";
          return `
            <tr>
              <td>
                <strong>${escapeHtml(r.area_name)}</strong>
                <div style="font-size:0.74rem;color:#68808a;">${escapeHtml(r.provider_name || "Unnamed")}</div>
                ${sampleBadge}
              </td>
              <td><span class="badge ${providerClass}">${escapeHtml(providerLabel)}</span></td>
              <td class="mono">
                <strong>${formatPkr(r.price_pkr)}</strong>
                <div style="font-size:0.72rem;color:#68808a;">${r.capacity_gallons.toLocaleString()} gal (${formatPkr(r.price_per_1000_gal)}/1k)</div>
              </td>
              <td>
                <span class="stars">${renderStars(r.rating)}</span>
                <div class="mono" style="font-size:0.72rem;color:#435c66;">${r.rating}/5</div>
              </td>
              <td style="font-size:0.8rem;color:#435c66;">${escapeHtml(r.note || "—")}</td>
            </tr>
          `;
        })
        .join("");
    }
  }

  async function fetchTankers() {
    const area = document.getElementById("area-filter").value || "all";
    const provider = document.getElementById("provider-filter").value || "all";
    const params = new URLSearchParams({ area, provider_type: provider });
    try {
      const res = await fetch(`/api/tankers?${params.toString()}`);
      if (!res.ok) throw new Error("Failed to load tankers");
      renderData(await res.json());
    } catch (_err) {
      document.getElementById("area-grid").innerHTML =
        `<div class="empty-state">Unable to load tanker rates right now.</div>`;
    }
  }

  function initForm() {
    document.getElementById("tanker-form").addEventListener("submit", async (evt) => {
      evt.preventDefault();
      const btn = document.getElementById("tanker-submit-btn");
      const fb = document.getElementById("tanker-feedback");
      btn.disabled = true;
      fb.hidden = true;

      try {
        const payload = {
          area_name: document.getElementById("tanker-area").value,
          provider_type: document.getElementById("tanker-provider-type").value,
          provider_name: document.getElementById("tanker-provider-name").value.trim() || null,
          capacity_gallons: Number(document.getElementById("tanker-capacity").value),
          price_pkr: Number(document.getElementById("tanker-price").value),
          rating: selectedRating,
          reporter_id: getOrCreateUserId("web"),
          note: document.getElementById("tanker-note").value.trim() || null,
        };
        const res = await fetch("/api/tankers", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Could not save tanker rate");

        fb.hidden = false;
        fb.className = "inline-feedback success";
        fb.textContent = `Saved ${data.area_name} rate (${formatPkr(data.price_pkr)})!`;
        showToast("Tanker rate added!", "success");
        document.getElementById("tanker-provider-name").value = "";
        document.getElementById("tanker-price").value = "";
        document.getElementById("tanker-note").value = "";
        await fetchTankers();
      } catch (err) {
        fb.hidden = false;
        fb.className = "inline-feedback error";
        fb.textContent = err.message;
      } finally {
        btn.disabled = false;
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    initLangToggle();
    initStarPicker();
    initForm();
    document.getElementById("area-filter").addEventListener("change", fetchTankers);
    document.getElementById("provider-filter").addEventListener("change", fetchTankers);
    document.addEventListener("pn:langchange", () => {
      if (lastData) renderData(lastData);
    });
    fetchTankers();
  });
})();
