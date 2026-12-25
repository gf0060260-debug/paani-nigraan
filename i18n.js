/* Bilingual English + Roman Urdu helper for Paani Nigraan */
(function () {
  const STORAGE_KEY = "pn_lang_mode";

  const DICT = {
    app_sub: {
      en: "Karachi Water Tracker",
      ru: "Karachi Paani Tracker",
    },
    nav_map: {
      en: "Map",
      ru: "Naqsha",
    },
    nav_tankers: {
      en: "Tankers",
      ru: "Paani Tanker",
    },
    btn_report: {
      en: "Report",
      ru: "Shikayat",
    },
    type_all: {
      en: "All",
      ru: "Sab",
    },
    type_leak: {
      en: "Leak",
      ru: "Paani Leak",
    },
    type_no_water: {
      en: "No Water",
      ru: "Paani Band",
    },
    type_flooding: {
      en: "Flooding",
      ru: "Sailaab",
    },
    status_all: {
      en: "All",
      ru: "Sab",
    },
    status_active: {
      en: "Active",
      ru: "Jaari",
    },
    status_open: {
      en: "Open",
      ru: "Khula",
    },
    status_in_progress: {
      en: "In Progress",
      ru: "Kaam Jari",
    },
    status_resolved: {
      en: "Resolved",
      ru: "Hal",
    },
    filter_type: {
      en: "Type",
      ru: "Qisam",
    },
    filter_status: {
      en: "Status",
      ru: "Haalat",
    },
    priority_list: {
      en: "Priority List",
      ru: "Aham List",
    },
    priority_hint: {
      en: "Most confirmed + oldest first",
      ru: "Zyada log + purane pehle",
    },
    sample_data: {
      en: "Sample data",
      ru: "Namoona data",
    },
    high_risk: {
      en: "High Risk",
      ru: "Zyada Khatra",
    },
    preview_rain: {
      en: "Preview Flood Alert",
      ru: "Barish Alert Demo",
    },
    exit_preview_rain: {
      en: "Stop Rain Demo",
      ru: "Demo Band Karein",
    },
    confirm_resolved: {
      en: "Confirm Resolved",
      ru: "Hal ho gaya",
    },
    still_issue: {
      en: "Still an Issue",
      ru: "Abhi bhi masla",
    },
    nearby_confirm_heading: {
      en: "Nearby User Verification",
      ru: "Qareebi Log Tasdeeq",
    },
    admin_heading: {
      en: "Admin Status Update",
      ru: "Admin Status Tabdeeli",
    },
    reports_timeline: {
      en: "Reports",
      ru: "Shikayatein",
    },
    tanker_title: {
      en: "Water Tanker Rates & Ratings",
      ru: "Paani Tanker Rates aur Rating",
    },
    tanker_desc: {
      en: "Compare Karachi tanker prices per 1,000 gallons and community ratings by area.",
      ru: "Karachi ke har ilaqay ke tanker rates aur logon ki rating dekhein.",
    },
    add_tanker: {
      en: "Add Tanker Rate",
      ru: "Naya Rate Dalein",
    },
    area_summary: {
      en: "Rates by Area",
      ru: "Ilaqay ke Rates",
    },
    recent_reports: {
      en: "Recent Submissions",
      ru: "Taaza Reports",
    },
    search_placeholder: {
      en: "Search area or note...",
      ru: "Ilaqa ya note dhoondein...",
    },
    confirmations: {
      en: "users",
      ru: "log",
    },
    hours_ago: {
      en: "h old",
      ru: "ghante purana",
    },
    submit_report: {
      en: "Submit Water Report",
      ru: "Paani Shikayat Bhejein",
    },
    kwsb_hydrant: {
      en: "KWSB Hydrant",
      ru: "Sarkari Hydrant",
    },
    private: {
      en: "Private",
      ru: "Private",
    },
  };

  function getMode() {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved === "en" || saved === "ru" || saved === "both") return saved;
    } catch (_err) {
      // ignore storage failure
    }
    return "both";
  }

  function setMode(mode) {
    try {
      localStorage.setItem(STORAGE_KEY, mode);
    } catch (_err) {
      // ignore storage failure
    }
    applyTranslations();
    document.dispatchEvent(new CustomEvent("pn:langchange", { detail: { mode } }));
  }

  function t(key, overrideMode) {
    const entry = DICT[key];
    if (!entry) return key;
    const mode = overrideMode || getMode();
    if (mode === "en") return entry.en;
    if (mode === "ru") return entry.ru;
    if (entry.en === entry.ru) return entry.en;
    return `${entry.en} / ${entry.ru}`;
  }

  function applyTranslations() {
    const mode = getMode();
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.getAttribute("data-i18n");
      el.textContent = t(key, mode);
    });
    document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
      const key = el.getAttribute("data-i18n-placeholder");
      el.setAttribute("placeholder", t(key, mode));
    });
    document.querySelectorAll(".lang-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-lang") === mode);
    });
  }

  function initLangToggle() {
    document.querySelectorAll(".lang-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        setMode(btn.getAttribute("data-lang"));
      });
    });
    applyTranslations();
  }

  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function getOrCreateUserId(prefix = "web") {
    const key = "pn_device_user_id";
    try {
      let existing = localStorage.getItem(key);
      if (!existing) {
        existing = `${prefix}_${Math.random().toString(36).slice(2, 10)}`;
        localStorage.setItem(key, existing);
      }
      return existing;
    } catch (_err) {
      return `${prefix}_guest`;
    }
  }

  function showToast(message, kind = "info") {
    let container = document.getElementById("toast-container");
    if (!container) {
      container = document.createElement("div");
      container.id = "toast-container";
      container.className = "toast-container";
      document.body.appendChild(container);
    }
    const toast = document.createElement("div");
    toast.className = `toast ${kind}`;
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => {
      toast.remove();
    }, 4200);
  }

  window.PN = {
    t,
    getMode,
    setMode,
    applyTranslations,
    initLangToggle,
    escapeHtml,
    getOrCreateUserId,
    showToast,
  };
})();
