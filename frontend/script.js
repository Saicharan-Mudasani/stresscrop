"use strict";

const API_URL =
    window.location.protocol.startsWith("http") && window.location.pathname.startsWith("/ui")
        ? window.location.origin
        : "http://127.0.0.1:8000";

const state = {
    officer: null,
    filtersMeta: null,
    dashboard: null,
    currentRoute: "login",
    previousRoute: "village",
    summaryTier: "ALL",
    selectedDrilldownVillageId: null,
    currentAnalysis: null,
    lastRegisteredFarmerId: null,
    lang: localStorage.getItem("gd_lang") || "en",
    theme: localStorage.getItem("gd_theme") || "light",
    farmerPage: 1,
    farmerPageSize: 6,
    charts: {}
};

const AUTH_TOKEN_KEY = "gd_auth_token";

function getAuthToken() {
    return localStorage.getItem(AUTH_TOKEN_KEY) || "";
}

function setAuthToken(token) {
    if (token) localStorage.setItem(AUTH_TOKEN_KEY, token);
    else localStorage.removeItem(AUTH_TOKEN_KEY);
}

async function apiFetch(url, options = {}) {
    const token = getAuthToken();
    const headers = new Headers(options.headers || {});
    if (token) {
        headers.set("Authorization", `Bearer ${token}`);
    }
    const res = await fetch(url, { ...options, headers });
    if (res.status === 401 && !url.includes("/api/auth/login")) {
        clearAuthSession("Session expired. Please sign in again.");
    }
    return res;
}

function clearAuthSession(message = "") {
    setAuthToken("");
    state.officer = null;
    state.dashboard = null;
    state.filtersMeta = null;
    state.currentAnalysis = null;
    if ($("drawerProfileBox")) $("drawerProfileBox").classList.add("hidden");
    if ($("logoutBtn")) $("logoutBtn").classList.add("hidden");
    if ($("headerLogoutBtn")) $("headerLogoutBtn").classList.add("hidden");
    updateHomeHeroButton();
    closeDrawer();
    showPage(message ? "login" : "home");
    if (message && $("loginMessage")) {
        $("loginMessage").textContent = message;
        $("loginMessage").className = "login-msg";
        $("loginMessage").classList.remove("hidden");
    }
}

function applyOfficerSession(officer) {
    state.officer = officer;
    const isVO = officer.role === "village_officer";
    const isAdmin = officer.role === "admin";
    const roleLabel = isAdmin ? "District Supervisor (All)" : isVO ? "Village Officer" : "Mandal Officer";
    const scopeLabel = isAdmin
        ? "All Mandals & All Villages"
        : isVO
            ? `${officer.assigned_village_name || "Village"} (${officer.assigned_mandal_name || "Mandal"})`
            : `${officer.assigned_mandal_name || "Mandal"} (${officer.district_name || "District"})`;

    if ($("drawerProfileBox")) $("drawerProfileBox").classList.remove("hidden");
    if ($("profileOfficerName")) $("profileOfficerName").textContent = officer.officer_name;
    if ($("profileOfficerRole")) $("profileOfficerRole").textContent = roleLabel;
    if ($("profileOfficerScope")) $("profileOfficerScope").textContent = scopeLabel;
    if ($("logoutBtn")) $("logoutBtn").classList.remove("hidden");
    if ($("headerLogoutBtn")) $("headerLogoutBtn").classList.remove("hidden");

    document.querySelectorAll(".drawer-link[data-role-allow]").forEach((btn) => {
        const allowed = (btn.getAttribute("data-role-allow") || "").split(",");
        btn.classList.toggle("hidden", !allowed.includes(officer.role));
    });
    updateHomeHeroButton();
}

const I18N = {
    en: {
        nav_village: "Village Officer",
        nav_mandal: "Mandal Officer",
        nav_reports: "Reports",
        nav_home: "Back to Home",
        badge_ready: "Smart Crop Helper",
        loading_msg: "Loading farm data...",
        hero_kicker: "Easy Crop Health & Watering Guide",
        hero_sub: "Check crop stress and see which farm needs water first",
        hero_cta: "Open Menu",
        vo_title: "Farmers & Their Fields",
        vo_sub: "See all farmers, check crop health, or add a new farmer",
        btn_summary_list: "Summary (Need Water)",
        btn_add_farmer: "+ Add Farmer",
        kpi_farmers: "Total Farmers",
        kpi_fields: "Total Fields",
        kpi_high_stress: "High Stress Fields",
        kpi_high_prio: "Need Water Now",
        lbl_village: "Village",
        lbl_stress: "Crop Health",
        lbl_sort: "Sort By",
        lbl_search: "Search Farmer",
        th_farmer: "Farmer Name",
        th_id: "ID",
        th_village: "Village",
        th_crops: "Crops",
        th_area: "Farm Size",
        th_status: "Crop Health",
        th_action: "Action",
        tab_overview: "1. Overview & Crops",
        tab_water: "2. Water & Weather",
        tab_actions: "3. Action & Decisions",
        tab_history: "4. Past Readings",
        btn_back_list: "← Back to Farmer List",
        sum_title: "Farmers Who Need Water First",
        sum_sub: "Shows farmers from most urgent to least urgent in simple words",
        prio_high: "Water Now",
        prio_med: "Water Soon",
        prio_low: "Safe",
        tier_all: "All Farmers",
        btn_summary_row: "Summary",
        btn_analyze_row: "Analyze",
        theme_dark: "Dark Mode",
        theme_light: "Light Mode",
        lang_switch: "తెలుగు",
        opt_all_villages: "All Villages",
        opt_all_mandals: "All Mandals",
        opt_all_levels: "All Levels",
        opt_high_stress: "High Stress",
        opt_med_stress: "Medium Stress",
        opt_low_stress: "Healthy (Low)",
        opt_sort_newest: "Newest First",
        opt_sort_prio: "Need Water First",
        opt_sort_name: "Name (A–Z)",
        ph_search: "Name, ID, village, or crop...",
        mo_title: "Mandal-level Crop & Water Check",
        mo_sub: "Summary of all villages in the selected mandal",
        mo_kpi_villages: "Villages",
        mo_kpi_split: "High / Med / Low",
        rep_title: "Reports & Downloads",
        rep_sub: "Download PDF or Excel reports from live farm records",
        btn_pdf: "Export PDF",
        btn_excel: "Export Excel",
        modal_crops_heading: "Crop-by-Crop Status & Water Needed",
        modal_open_full: "Open Full Charts & Details",
        modal_close: "Close",
    },
    te: {
        nav_village: "గ్రామ అధికారి",
        nav_mandal: "మండల అధికారి",
        nav_reports: "నివేదికలు",
        nav_home: "హోమ్‌కు వెళ్ళండి",
        badge_ready: "పంట నీటి సహాయకుడు",
        loading_msg: "రైతుల వివరాలు లోడ్ అవుతున్నాయి...",
        hero_kicker: "సులభమైన పంట ఆరోగ్యం & నీటి మార్గదర్శి",
        hero_sub: "పంట ఒత్తిడిని తనిఖీ చేసి, ఏ పొలానికి ముందు నీరు అవసరమో చూడండి",
        hero_cta: "మెనూ తెరవండి",
        vo_title: "రైతులు & వారి పొలాలు",
        vo_sub: "రైతుల జాబితా చూడండి, పంట ఆరోగ్యం తనిఖీ చేయండి లేదా కొత్త రైతును చేర్చండి",
        btn_summary_list: "సారాంశం (నీరు అవసరమైనవారు)",
        btn_add_farmer: "+ కొత్త రైతును చేర్చండి",
        kpi_farmers: "మొత్తం రైతులు",
        kpi_fields: "మొత్తం పొలాలు",
        kpi_high_stress: "అధిక ఒత్తిడి పొలాలు",
        kpi_high_prio: "వెంటనే నీరు కావాలి",
        lbl_village: "గ్రామం",
        lbl_stress: "పంట స్థితి",
        lbl_sort: "క్రమం",
        lbl_search: "రైతును వెతకండి",
        th_farmer: "రైతు పేరు",
        th_id: "ఐడి",
        th_village: "గ్రామం",
        th_crops: "పంటలు",
        th_area: "విస్తీర్ణం",
        th_status: "పంట ఆరోగ్యం",
        th_action: "చర్య",
        tab_overview: "1. వివరాలు & పంటలు",
        tab_water: "2. నీరు & వాతావరణం",
        tab_actions: "3. చర్యలు & నిర్ణయాలు",
        tab_history: "4. పాత రీడింగులు",
        btn_back_list: "← రైతుల జాబితాకు వెళ్ళండి",
        sum_title: "ముందుగా నీరు అవసరమైన రైతులు",
        sum_sub: "అత్యవసరం నుండి సాధారణం వరకు సులభమైన వివరాలు",
        prio_high: "వెంటనే నీరు పెట్టాలి",
        prio_med: "త్వరలో నీరు పెట్టాలి",
        prio_low: "సురక్షితం",
        tier_all: "అందరు రైతులు",
        btn_summary_row: "సారాంశం",
        btn_analyze_row: "విశ్లేషణ",
        theme_dark: "డార్క్ మోడ్",
        theme_light: "లైట్ మోడ్",
        lang_switch: "English",
        opt_all_villages: "అన్ని గ్రామాలు",
        opt_all_mandals: "అన్ని మండలాలు",
        opt_all_levels: "అన్ని స్థాయిలు",
        opt_high_stress: "అధిక ఒత్తిడి",
        opt_med_stress: "మధ్యస్థ ఒత్తిడి",
        opt_low_stress: "ఆరోగ్యంగా (తక్కువ)",
        opt_sort_newest: "కొత్తవి ముందు",
        opt_sort_prio: "నీరు అవసరమైనవి ముందు",
        opt_sort_name: "పేరు (A–Z)",
        ph_search: "పేరు, ఐడి, గ్రామం లేదా పంట...",
        mo_title: "మండల స్థాయి పంట & నీటి పరిశీలన",
        mo_sub: "ఎంచుకున్న మండలంలోని అన్ని గ్రామాల సారాంశం",
        mo_kpi_villages: "గ్రామాలు",
        mo_kpi_split: "ఎక్కువ / మధ్య / తక్కువ",
        rep_title: "నివేదికలు & డౌన్‌లోడ్లు",
        rep_sub: "రైతుల వివరాల నుండి PDF లేదా Excel నివేదికలు పొందండి",
        btn_pdf: "PDF డౌన్‌లోడ్",
        btn_excel: "Excel డౌన్‌లోడ్",
        modal_crops_heading: "పంటల వారీగా స్థితి & అవసరమైన నీరు",
        modal_open_full: "పూర్తి చార్ట్లు & వివరాలు చూడండి",
        modal_close: "మూసివేయండి",
    }
};

const TE_TERMS = {
    "Cotton": "పత్తి",
    "Paddy": "వరి",
    "Maize": "మొక్కజొన్న",
    "Chilli": "మిర్చి",
    "Groundnut": "వేరుశెనగ",
    "Vegetative": "పెరుగుదల దశ",
    "Flowering": "పూత దశ",
    "Fruiting": "కాయ దశ",
    "Maturity": "పక్వత దశ",
    "High": "ఎక్కువ",
    "Medium": "మధ్యస్థం",
    "Low": "తక్కువ",
    "High Priority": "వెంటనే నీరు పెట్టాలి",
    "Medium Priority": "త్వరలో నీరు పెట్టాలి",
    "Low Priority": "సురక్షితం",
    "Aloor": "ఆలూర్",
    "Shabad": "షాబాద్",
    "Burgula": "బుర్గుల",
    "Farooqnagar": "ఫరూఖ్‌నగర్",
    "Polepally": "పోలేపల్లి",
    "Gangapur": "గంగాపూర్",
    "Angalakuduru": "అంగలకుదురు",
    "Pedaravuru": "పెదరావూరు",
    "Nidamarru": "నిడమర్రు",
    "Kambadur": "కంబదూర్",
    "Chevella": "చేవెళ్ళ",
    "Shadnagar": "షాద్‌నగర్",
    "Jadcherla": "జడ్చర్ల",
    "Tenali": "తెనాలి",
    "Mangalagiri": "మంగళగిరి",
    "Kalyandurg": "కళ్యాణదుర్గ్",
};

function trTerm(val) {
    if (!val) return val;
    if (state.lang !== "te") return val;
    const s = String(val);
    if (TE_TERMS[s]) return TE_TERMS[s];
    // Handle comma-separated crops or "High Stress" etc.
    if (s.includes(",")) {
        return s.split(",").map((part) => trTerm(part.trim())).join(", ");
    }
    return s;
}

function t(key) {
    return (I18N[state.lang] && I18N[state.lang][key]) || I18N.en[key] || key;
}

function applyTheme(theme) {
    state.theme = theme === "dark" ? "dark" : "light";
    localStorage.setItem("gd_theme", state.theme);
    document.documentElement.setAttribute("data-theme", state.theme);
    document.querySelectorAll(".js-theme-toggle").forEach((btn) => {
        btn.textContent = state.theme === "dark" ? t("theme_light") : t("theme_dark");
    });
}

function applyLanguage(lang) {
    state.lang = lang === "te" ? "te" : "en";
    localStorage.setItem("gd_lang", state.lang);
    document.querySelectorAll("[data-i18n]").forEach((el) => {
        const key = el.getAttribute("data-i18n");
        if (key) el.textContent = t(key);
    });
    document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
        const key = el.getAttribute("data-i18n-placeholder");
        if (key) el.setAttribute("placeholder", t(key));
    });
    document.querySelectorAll(".js-lang-toggle").forEach((btn) => {
        btn.textContent = t("lang_switch");
    });
    applyTheme(state.theme);
    updateHomeHeroButton();
    if (state.filtersMeta) {
        refreshLocalizedDropdowns();
    }
    if (state.dashboard) {
        renderVillageFarmerList();
        renderSummaryPage();
        renderMandalPage();
    }
    if (state.currentRoute === "analyze" && state.currentAnalysis?.farmer?.farmer_id) {
        openAnalyzePage(
            state.currentAnalysis.crops?.[0]?.field_id || null,
            state.previousRoute || "village",
            state.currentAnalysis.farmer.farmer_id
        );
    }
}

function refreshLocalizedDropdowns() {
    const f = state.filtersMeta;
    if (!f) return;
    [$("voVillageFilter"), $("summaryVillageFilter")].forEach((sel) => {
        if (!sel) return;
        const prev = sel.value;
        sel.innerHTML = `<option value="">${t("opt_all_villages")}</option>`;
        f.villages.forEach((v) => {
            const opt = document.createElement("option");
            opt.value = v.village_id;
            opt.textContent = `${trTerm(v.village_name)} (${trTerm(v.mandal_name)})`;
            sel.appendChild(opt);
        });
        sel.value = prev;
    });
    [$("mandalSelect"), $("repMandalSelect")].forEach((sel) => {
        if (!sel) return;
        const prev = sel.value;
        sel.innerHTML = `<option value="">${t("opt_all_mandals")}</option>`;
        f.mandals.forEach((m) => {
            const opt = document.createElement("option");
            opt.value = m.mandal_id;
            opt.textContent = `${trTerm(m.mandal_name)} (${m.district_name})`;
            sel.appendChild(opt);
        });
        sel.value = prev;
    });
}

document.querySelectorAll(".js-theme-toggle").forEach((btn) => {
    btn.addEventListener("click", () => applyTheme(state.theme === "dark" ? "light" : "dark"));
});
document.querySelectorAll(".js-lang-toggle").forEach((btn) => {
    btn.addEventListener("click", () => applyLanguage(state.lang === "en" ? "te" : "en"));
});

const $ = (id) => document.getElementById(id);

function setLoading(show) {
    $("globalLoading").classList.toggle("hidden", !show);
}

function setError(msg) {
    const el = $("globalError");
    if (msg) {
        el.textContent = msg;
        el.classList.remove("hidden");
    } else {
        el.textContent = "";
        el.classList.add("hidden");
    }
}

function stressBadge(label) {
    const span = document.createElement("span");
    const lower = String(label || "").toLowerCase();
    span.className =
        lower.includes("high") || lower.includes("ఎక్కువ") || lower.includes("వెంటనే") ? "badge badge-high" :
        lower.includes("med") || lower.includes("mod") || lower.includes("మధ్య") || lower.includes("త్వరలో") ? "badge badge-medium" :
        "badge badge-low";
    span.textContent = label;
    return span;
}

function destroyChart(id) {
    if (state.charts[id]) {
        state.charts[id].destroy();
        delete state.charts[id];
    }
}

function renderChart(canvasId, config) {
    const el = $(canvasId);
    if (!el || typeof Chart === "undefined") return;
    destroyChart(canvasId);
    state.charts[canvasId] = new Chart(el.getContext("2d"), config);
}

// ==========================================
// HAMBURGER DRAWER & PAGE ROUTING
// ==========================================

function openDrawer() {
    $("navDrawer").classList.add("open");
    $("drawerBackdrop").classList.remove("hidden");
    document.body.classList.add("drawer-open");
}

function closeDrawer() {
    $("navDrawer").classList.remove("open");
    $("drawerBackdrop").classList.add("hidden");
    document.body.classList.remove("drawer-open");
}

function updateHomeHeroButton() {
    const isAuthed = Boolean(getAuthToken() && state.officer);
    if ($("homeHamburgerBtn")) {
        $("homeHamburgerBtn").classList.toggle("hidden", !isAuthed);
    }
    if ($("heroOpenMenuBtn")) {
        $("heroOpenMenuBtn").textContent = isAuthed
            ? t("hero_cta")
            : (state.lang === "te" ? "లాగిన్" : "Login");
    }
}

function showPage(pageName, headerTitle = "") {
    if (pageName !== "login" && pageName !== "home" && (!getAuthToken() || !state.officer)) {
        pageName = "login";
    } else if (state.officer) {
        if (state.officer.role === "village_officer" && pageName === "mandal") {
            pageName = "village";
        }
        if (state.officer.role === "mandal_officer" && pageName === "add-farmer") {
            pageName = "mandal";
        }
    }

    document.querySelectorAll(".page").forEach((p) => {
        p.classList.remove("active");
        const inactiveVideo = p.querySelector("video.hero-video, video.login-video");
        if (inactiveVideo) inactiveVideo.pause();
    });
    const activePage = $(`page-${pageName}`);
    activePage.classList.add("active");
    const activeVideo = activePage.querySelector("video.hero-video, video.login-video");
    if (activeVideo) {
        activeVideo.muted = true;
        activeVideo.play().catch(() => {});
    }

    const hideHeader = pageName === "home" || pageName === "login";
    $("appHeader").classList.toggle("hidden", hideHeader);

    const routeMap = {
        login: "Officer Sign In",
        village: "Village Officer — Farmer List",
        analyze: "Village Officer — Field Analysis",
        summary: "Village Officer — Prioritised Risky Farmers",
        "add-farmer": "Village Officer — Register New Farmer",
        mandal: "Mandal Officer — Village Monitoring",
        reports: "Reports & Analytical Exports"
    };
    if (!hideHeader) {
        $("headerSectionTitle").textContent = headerTitle || routeMap[pageName] || "GramDrishti AI";
    }

    document.querySelectorAll(".drawer-link").forEach((btn) => {
        const target = btn.dataset.route;
        const activeGroup =
            pageName === target ||
            (target === "village" && ["analyze", "summary", "add-farmer"].includes(pageName));
        btn.classList.toggle("active", activeGroup);
    });

    state.currentRoute = pageName;
    closeDrawer();
    window.scrollTo({ top: 0, behavior: "smooth" });
}

$("homeHamburgerBtn").addEventListener("click", openDrawer);
$("heroOpenMenuBtn").addEventListener("click", () => {
    if (getAuthToken() && state.officer) {
        openDrawer();
    } else {
        showPage("login");
    }
});
if ($("loginBackHomeBtn")) {
    $("loginBackHomeBtn").addEventListener("click", () => showPage("home"));
}
$("headerHamburgerBtn").addEventListener("click", openDrawer);
$("closeDrawerBtn").addEventListener("click", closeDrawer);
$("drawerBackdrop").addEventListener("click", closeDrawer);

document.querySelectorAll(".drawer-link").forEach((btn) => {
    btn.addEventListener("click", async () => {
        const route = btn.dataset.route;
        showPage(route);
        if (!state.dashboard) {
            await loadAllData();
        }
        if (route === "mandal") renderMandalPage();
        if (route === "reports") await loadReportsPage();
    });
});

$("returnHomeBtn").addEventListener("click", () => showPage("home"));

// ==========================================
// DATA INITIALIZATION
// ==========================================

async function loadFilterOptions() {
    const [healthRes, filterRes] = await Promise.all([
        fetch(`${API_URL}/health`),
        apiFetch(`${API_URL}/api/filters`)
    ]);
    const health = await healthRes.json();
    const filters = await filterRes.json();
    if (!healthRes.ok || health.status !== "healthy") {
        throw new Error(health.detail || "Database unavailable");
    }

    const dbTag = health.db_backend ? ` (${health.db_backend.toUpperCase()})` : "";
    $("dbStatusBadge").textContent = `Database & ML Ready${dbTag}`;
    $("dbStatusBadge").className = "status-pill status-ok";
    state.filtersMeta = filters;

    // Populate Village dropdowns (Village Officer, Summary, Add Farmer, Reports)
    const voVil = $("voVillageFilter");
    const sumVil = $("summaryVillageFilter");
    const addVil = $("addVillageSelect");
    [voVil, sumVil].forEach((sel) => {
        sel.innerHTML = '<option value="">All Villages</option>';
        filters.villages.forEach((v) => {
            const opt = document.createElement("option");
            opt.value = v.village_id;
            opt.textContent = `${v.village_name} (${v.mandal_name})`;
            sel.appendChild(opt);
        });
    });

    addVil.innerHTML = "";
    filters.villages.forEach((v) => {
        const opt = document.createElement("option");
        opt.value = v.village_id;
        opt.textContent = `${v.village_name} — ${v.mandal_name} (${v.district_name})`;
        addVil.appendChild(opt);
    });

    // Mandal dropdowns (Mandal Officer & Reports)
    [$("mandalSelect"), $("repMandalSelect")].forEach((sel) => {
        sel.innerHTML = '<option value="">All Mandals</option>';
        filters.mandals.forEach((m) => {
            const opt = document.createElement("option");
            opt.value = m.mandal_id;
            opt.textContent = `${m.mandal_name} (${m.district_name})`;
            sel.appendChild(opt);
        });
    });

    // Reports crop & date bounds
    const repCrop = $("repCropSelect");
    repCrop.innerHTML = '<option value="">All Crops</option>';
    filters.crop_types.forEach((c) => {
        const opt = document.createElement("option");
        opt.value = c;
        opt.textContent = c;
        repCrop.appendChild(opt);
    });
    populateReportVillages();

    if (filters.date_bounds?.min_date) $("repDateFrom").value = filters.date_bounds.min_date;
    if (filters.date_bounds?.max_date) $("repDateTo").value = filters.date_bounds.max_date;

    const today = new Date().toISOString().slice(0, 10);
    $("addObsDate").value = today;
    refreshLocalizedDropdowns();
}

async function loadAllData(refreshFilters = false) {
    setLoading(true);
    setError("");
    try {
        if (!state.filtersMeta || refreshFilters) {
            await loadFilterOptions();
        }
        const res = await apiFetch(`${API_URL}/api/dashboard`);
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Failed to load data");
        state.dashboard = data;

        populateExistingFarmerSelect();
        renderVillageFarmerList();
        renderSummaryPage();
        renderMandalPage();
    } catch (err) {
        $("dbStatusBadge").textContent = "Server / DB Offline";
        $("dbStatusBadge").className = "status-pill status-err";
        setError(`Could not connect to backend: ${err.message}`);
    } finally {
        setLoading(false);
    }
}

function populateExistingFarmerSelect() {
    const sel = $("addExistingFarmerSelect");
    if (!sel || !state.dashboard?.farmer_directory) return;
    const prev = sel.value;
    sel.innerHTML = '<option value="">New Farmer (Create New Record)</option>';
    state.dashboard.farmer_directory.forEach((f) => {
        const opt = document.createElement("option");
        opt.value = f.farmer_id;
        opt.textContent = `${f.farmer_name} (${f.farmer_code} — ${f.village_name})`;
        sel.appendChild(opt);
    });
    if (prev && state.dashboard.farmer_directory.some((f) => String(f.farmer_id) === String(prev))) {
        sel.value = prev;
    }
}

// ==========================================
// 2. VILLAGE OFFICER – FARMER LIST (PAGINATED HORIZONTAL TABLE)
// ==========================================

function renderVillageFarmerList() {
    if (!state.dashboard) return;
    const tbody = $("farmerTableBody");
    const pageInfo = $("farmerPageInfo");
    const pageBtns = $("farmerPageButtons");
    if (!tbody) return;
    tbody.innerHTML = "";

    const sum = state.dashboard.summary || {};
    if ($("voKpiFarmers")) $("voKpiFarmers").textContent = (state.dashboard.farmer_directory || []).length;
    if ($("voKpiFields")) $("voKpiFields").textContent = sum.total_fields ?? 0;
    if ($("voKpiHighStress")) $("voKpiHighStress").textContent = sum.high_stress_fields ?? 0;
    if ($("voKpiHighPrio")) $("voKpiHighPrio").textContent = sum.high_priority_count ?? 0;

    const vilFilter = $("voVillageFilter").value;
    const stressFilter = $("voStressFilter") ? $("voStressFilter").value : "";
    const sortBy = $("voSortSelect") ? $("voSortSelect").value : "newest";
    const search = ($("voSearchInput").value || "").trim().toLowerCase();

    let rows = [...(state.dashboard.farmer_directory || [])];
    if (vilFilter) {
        rows = rows.filter((r) => String(r.village_id) === String(vilFilter));
    }
    if (stressFilter) {
        rows = rows.filter((r) => String(r.stress_status).toLowerCase() === stressFilter.toLowerCase());
    }
    if (search) {
        rows = rows.filter((r) =>
            `${r.farmer_name} ${r.farmer_code} ${r.farmer_alt_code} ${r.village_name} ${r.crops_display}`
                .toLowerCase()
                .includes(search)
        );
    }

    if (sortBy === "newest") {
        rows.sort((a, b) => b.farmer_id - a.farmer_id);
    } else if (sortBy === "priority") {
        rows.sort((a, b) => (b.primary_priority_score ?? -1) - (a.primary_priority_score ?? -1));
    } else if (sortBy === "name") {
        rows.sort((a, b) => a.farmer_name.localeCompare(b.farmer_name));
    }

    const total = rows.length;
    $("voCountBadge").textContent = state.lang === "te" ? `${total} రైతు(లు)` : `${total} farmer(s)`;

    if (!total) {
        const tr = document.createElement("tr");
        tr.innerHTML = '<td colspan="8" class="empty-state">No registered farmers match your current selection.</td>';
        tbody.appendChild(tr);
        if (pageInfo) pageInfo.textContent = "Showing 0 of 0 farmers";
        if (pageBtns) pageBtns.innerHTML = "";
        return;
    }

    const totalPages = Math.max(1, Math.ceil(total / state.farmerPageSize));
    if (state.farmerPage > totalPages) state.farmerPage = totalPages;
    if (state.farmerPage < 1) state.farmerPage = 1;

    const startIdx = (state.farmerPage - 1) * state.farmerPageSize;
    const endIdx = Math.min(startIdx + state.farmerPageSize, total);
    const pageRows = rows.slice(startIdx, endIdx);

    pageRows.forEach((r, idx) => {
        const tr = document.createElement("tr");
        if (state.lastRegisteredFarmerId && r.farmer_id === state.lastRegisteredFarmerId) {
            tr.className = "row-highlight";
        }

        const tdNo = document.createElement("td");
        tdNo.textContent = String(startIdx + idx + 1);

        const tdName = document.createElement("td");
        tdName.style.fontWeight = "600";
        tdName.textContent = r.farmer_name;

        const tdId = document.createElement("td");
        tdId.textContent = r.farmer_code;

        const tdVillage = document.createElement("td");
        tdVillage.textContent = trTerm(r.village_name);

        const tdCrops = document.createElement("td");
        tdCrops.textContent = trTerm(r.crops_display);

        const tdArea = document.createElement("td");
        tdArea.textContent = state.lang === "te" ? `${Number(r.total_area_ha).toFixed(1)} హె.` : `${Number(r.total_area_ha).toFixed(1)} Ha`;

        const tdStress = document.createElement("td");
        tdStress.appendChild(stressBadge(trTerm(r.stress_status)));

        const tdAction = document.createElement("td");
        const sumBtn = document.createElement("button");
        sumBtn.type = "button";
        sumBtn.className = "btn-summary-row";
        sumBtn.textContent = t("btn_summary_row");
        sumBtn.addEventListener("click", () => openSimpleFarmerSummary(r.farmer_id, r.primary_field_id));

        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn-analyze-row";
        btn.textContent = t("btn_analyze_row");
        btn.addEventListener("click", () => openAnalyzePage(r.primary_field_id, "village", r.farmer_id));
        tdAction.append(sumBtn, btn);

        tr.append(tdNo, tdName, tdId, tdVillage, tdCrops, tdArea, tdStress, tdAction);
        tbody.appendChild(tr);
    });

    if (pageInfo) {
        pageInfo.textContent =
            state.lang === "te"
                ? `${total} మందిలో ${startIdx + 1}–${endIdx} చూపిస్తోంది`
                : `Showing ${startIdx + 1}–${endIdx} of ${total} farmers`;
    }
    if (pageBtns) {
        pageBtns.innerHTML = "";
        const prevBtn = document.createElement("button");
        prevBtn.type = "button";
        prevBtn.className = "page-num-btn";
        prevBtn.textContent = "‹";
        prevBtn.disabled = state.farmerPage <= 1;
        prevBtn.addEventListener("click", () => {
            state.farmerPage -= 1;
            renderVillageFarmerList();
        });
        pageBtns.appendChild(prevBtn);

        for (let p = 1; p <= totalPages; p++) {
            const pBtn = document.createElement("button");
            pBtn.type = "button";
            pBtn.className = `page-num-btn${p === state.farmerPage ? " active" : ""}`;
            pBtn.textContent = String(p);
            pBtn.addEventListener("click", () => {
                state.farmerPage = p;
                renderVillageFarmerList();
            });
            pageBtns.appendChild(pBtn);
        }

        const nextBtn = document.createElement("button");
        nextBtn.type = "button";
        nextBtn.className = "page-num-btn";
        nextBtn.textContent = "›";
        nextBtn.disabled = state.farmerPage >= totalPages;
        nextBtn.addEventListener("click", () => {
            state.farmerPage += 1;
            renderVillageFarmerList();
        });
        pageBtns.appendChild(nextBtn);
    }
}

$("voVillageFilter").addEventListener("change", () => {
    state.farmerPage = 1;
    renderVillageFarmerList();
});
if ($("voStressFilter")) {
    $("voStressFilter").addEventListener("change", () => {
        state.farmerPage = 1;
        renderVillageFarmerList();
    });
}
if ($("voSortSelect")) {
    $("voSortSelect").addEventListener("change", () => {
        state.farmerPage = 1;
        renderVillageFarmerList();
    });
}
$("voSearchInput").addEventListener("input", () => {
    state.farmerPage = 1;
    renderVillageFarmerList();
});

// ==========================================
// 2B. ANALYZE BUTTON – MULTI-CROP FARMER ANALYSIS & IRRIGATION RECOMMENDATION
// ==========================================

function _fmtVal(val, suffix = "", digits = null) {
    if (val === null || val === undefined || val === "") return "Unavailable";
    const num = digits !== null && typeof val === "number" ? val.toFixed(digits) : val;
    return suffix ? `${num}${suffix}` : String(num);
}

function setAnalyzeTab(tabName) {
    document.querySelectorAll("#analyzeTabs .tier-btn").forEach((b) => {
        b.classList.toggle("active", b.dataset.atab === tabName);
    });
    document.querySelectorAll(".analyze-tab-pane").forEach((pane) => {
        const match = pane.dataset.atabPane === tabName;
        pane.classList.toggle("hidden", !match);
        pane.classList.toggle("active", match);
    });
}

document.querySelectorAll("#analyzeTabs .tier-btn").forEach((btn) => {
    btn.addEventListener("click", () => setAnalyzeTab(btn.dataset.atab));
});

if ($("rainScenarioSelect")) {
    $("rainScenarioSelect").addEventListener("change", () => {
        if (state.currentAnalysis?.farmer?.farmer_id) {
            openAnalyzePage(
                state.currentAnalysis.crops?.[0]?.field_id || null,
                state.previousRoute || "village",
                state.currentAnalysis.farmer.farmer_id,
                true
            );
        }
    });
}

if ($("editFarmerToggleBtn") && $("editFarmerForm")) {
    $("editFarmerToggleBtn").addEventListener("click", () => {
        const f = state.currentAnalysis?.farmer;
        if (!f) return;
        $("editFarmerName").value = f.farmer_name || "";
        $("editFarmerPhone").value = f.phone || "";
        const vSel = $("editFarmerVillage");
        if (vSel && state.filtersMeta?.villages) {
            vSel.innerHTML = "";
            state.filtersMeta.villages.forEach((v) => {
                const op = document.createElement("option");
                op.value = v.village_id;
                op.textContent = `${trTerm(v.village_name)} (${trTerm(v.mandal_name)})`;
                vSel.appendChild(op);
            });
            vSel.value = String(f.village_id);
        }
        $("editFarmerForm").classList.toggle("hidden");
    });

    $("editFarmerForm").addEventListener("submit", async (e) => {
        e.preventDefault();
        const fid = state.currentAnalysis?.farmer?.farmer_id;
        if (!fid) return;
        setError("");
        try {
            const res = await apiFetch(`${API_URL}/api/farmers/${fid}`, {
                method: "PUT",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    farmer_name: $("editFarmerName").value.trim(),
                    phone: $("editFarmerPhone").value.trim(),
                    village_id: Number($("editFarmerVillage").value),
                }),
            });
            const d = await res.json();
            if (!res.ok) throw new Error(d.detail || "Failed to update farmer");
            $("editFarmerForm").classList.add("hidden");
            await loadAllData();
            await openAnalyzePage(state.currentAnalysis.crops?.[0]?.field_id || null, state.previousRoute || "village", fid, true);
        } catch (err) {
            setError(err.message);
        }
    });
}

if ($("deleteFarmerBtn")) {
    $("deleteFarmerBtn").addEventListener("click", async () => {
        const f = state.currentAnalysis?.farmer;
        if (!f) return;
        if (!confirm(`Delete farmer ${f.farmer_name} (${f.farmer_code}) and all their fields?`)) return;
        setError("");
        try {
            const res = await apiFetch(`${API_URL}/api/farmers/${f.farmer_id}`, { method: "DELETE" });
            const d = await res.json();
            if (!res.ok) throw new Error(d.detail || "Failed to delete farmer");
            await loadAllData();
            showPage("village");
        } catch (err) {
            setError(err.message);
        }
    });
}

async function openAnalyzePage(fieldId, returnPage = "village", farmerId = null, keepTab = false) {
    state.previousRoute = returnPage;
    if (!keepTab) setAnalyzeTab("overview");
    showPage("analyze", "Farmer Crop Check & Watering Plan");
    setLoading(true);
    setError("");

    try {
        let resolvedFarmerId = farmerId;
        if (!resolvedFarmerId && state.dashboard?.field_records) {
            const match = state.dashboard.field_records.find((r) => r.field_id === fieldId);
            if (match) resolvedFarmerId = match.farmer_id;
        }
        if (!resolvedFarmerId) {
            const fRes = await apiFetch(`${API_URL}/api/fields/${fieldId}/detail`);
            const fData = await fRes.json();
            if (!fRes.ok) throw new Error(fData.detail || "Unable to locate farmer for this field");
            resolvedFarmerId = fData.field.farmer_id;
        }

        const rainVal = $("rainScenarioSelect") ? $("rainScenarioSelect").value : "";
        const qs = `?lang=${state.lang}${fieldId ? `&field_id=${fieldId}` : ""}${rainVal !== "" ? `&rain_override_mm=${rainVal}` : ""}`;
        const res = await apiFetch(`${API_URL}/api/farmers/${resolvedFarmerId}/analysis${qs}`);
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Failed to load multi-crop farmer analysis");
        state.currentAnalysis = data;

        const farmer = data.farmer;
        const crops = data.crops || [];
        const alloc = data.water_allocation || {};
        const weather = data.rainfall_forecast || {};
        const methods = data.irrigation_methods || [];
        const plan = data.action_plan || [];

        const modelTag = data.model_version ? ` | Model ${data.model_version} (${data.generated_at || ""})` : "";
        if ($("analyzeHeading")) {
            $("analyzeHeading").textContent = `${farmer.farmer_name} (${farmer.farmer_code}) — Multi-Crop Analysis`;
        }
        if ($("analyzeSubheading")) {
            $("analyzeSubheading").textContent =
                `${farmer.village_name} Village, ${farmer.mandal_name} Mandal, ${farmer.district} | Phone: ${farmer.phone || "Unavailable"}${modelTag}`;
        }

        // A. Farmer Overview
        const overviewEl = $("analyzeFarmerOverview");
        if (overviewEl) {
            overviewEl.innerHTML = "";
            [
                ["Farmer Name & ID", `${farmer.farmer_name} (${farmer.farmer_code})`],
                ["Village / Mandal", `${farmer.village_name} / ${farmer.mandal_name}`],
                ["Total Cultivated Area", `${farmer.total_cultivated_area_acres} acres`],
                ["Crops Cultivated", `${farmer.number_of_crops} (${farmer.cultivated_crops.join(", ") || "None"})`]
            ].forEach(([k, v]) => {
                const item = document.createElement("div");
                item.className = "kv-item";
                const sp = document.createElement("span"); sp.textContent = k;
                const st = document.createElement("strong"); st.textContent = v;
                item.append(sp, st);
                overviewEl.appendChild(item);
            });
        }

        // B. Individual Crop Risk Analysis Cards
        const cropsGrid = $("analyzeCropsGrid");
        cropsGrid.innerHTML = "";
        if (!crops.length) {
            const empty = document.createElement("div");
            empty.className = "empty-state";
            empty.textContent = "No crops or fields are registered for this farmer in the database.";
            cropsGrid.appendChild(empty);
        } else {
            crops.forEach((c) => {
                const card = document.createElement("div");
                const stCls = c.stress_display ? c.stress_display.toLowerCase() : "low";
                card.className = `crop-analysis-card stress-${stCls}`;

                const head = document.createElement("div");
                head.className = "farmer-card-head";
                const left = document.createElement("div");
                const title = document.createElement("div");
                title.className = "farmer-name";
                title.textContent = `${c.crop_type} — ${c.field_code}`;
                const sub = document.createElement("div");
                sub.className = "farmer-ids";
                sub.textContent = `${c.field_name} • ${c.area_acres !== null ? c.area_acres + " acres" : "Area unavailable"}`;
                left.append(title, sub);
                head.append(left, stressBadge(`${c.stress_display} Stress`));

                const kv = document.createElement("div");
                kv.className = "crop-primary-grid";
                const smPct = c.soil_moisture_m3_m3 !== null ? `${(c.soil_moisture_m3_m3 * 100).toFixed(1)}%` : "Unavailable";
                [
                    ["Crop Stage", trTerm(_fmtVal(c.growth_stage))],
                    ["Soil Water", smPct],
                    ["Stress Score", c.predicted_stress_index !== null ? `${c.predicted_stress_index.toFixed(2)}` : "Unavailable"],
                    ["Priority", `#${c.farmer_crop_priority} (${trTerm(c.priority_tier)})`]
                ].forEach(([lbl, val]) => {
                    const box = document.createElement("div");
                    box.className = "kv-item";
                    const sp = document.createElement("span"); sp.textContent = lbl;
                    const st = document.createElement("strong"); st.textContent = val;
                    box.append(sp, st);
                    kv.appendChild(box);
                });

                const actionLine = document.createElement("div");
                actionLine.className = "crop-action-line";
                actionLine.innerHTML = `<strong>Action:</strong> `;
                actionLine.appendChild(document.createTextNode(c.recommended_action || "Monitor field."));

                const details = document.createElement("details");
                details.className = "crop-details";
                const sumToggle = document.createElement("summary");
                sumToggle.textContent = "More Details & Plot Controls ▾";
                details.appendChild(sumToggle);

                const secInfo = document.createElement("div");
                secInfo.className = "muted-text";
                secInfo.style.fontSize = "12.5px";
                secInfo.style.marginBottom = "8px";
                const tempTxt = c.air_temperature_c !== null ? `${c.air_temperature_c.toFixed(1)} °C / ${_fmtVal(c.relative_humidity_pct, "%", 0)}` : "N/A";
                const rainTxt = _fmtVal(c.rainfall_mm_day, " mm/day", 1);
                secInfo.textContent = `Temp/Humidity: ${tempTxt} • Rain: ${rainTxt} • Soil: ${c.soil_type || "N/A"} • Method: ${c.irrigation_method || "N/A"}`;

                const reasons = document.createElement("ul");
                reasons.className = "why-list";
                (c.diagnostic_notes || []).slice(0, 3).forEach((note) => {
                    const li = document.createElement("li");
                    li.textContent = note;
                    reasons.appendChild(li);
                });

                const wbDiv = document.createElement("div");
                wbDiv.className = "wb-chips";
                if (c.water_balance) {
                    const wb = c.water_balance;
                    const ksLabel = wb.ks_coefficient < 0.7 ? "Plant Water: Needs Water" : wb.ks_coefficient < 0.95 ? "Plant Water: Slightly Dry" : "Plant Water: Good";
                    const ksCls = wb.ks_coefficient < 0.7 ? "crit" : wb.ks_coefficient < 0.95 ? "warn" : "";
                    const vpdLabel = wb.vpd_kpa >= 3.0 ? "Air: Very Hot & Dry" : wb.vpd_kpa >= 2.0 ? "Air: Warm & Dry" : "Air: Comfortable";
                    const vpdCls = wb.vpd_kpa >= 3.0 ? "crit" : wb.vpd_kpa >= 2.0 ? "warn" : "";
                    const fcPct = Math.round(wb.field_capacity * 100);
                    [
                        [ksLabel, ksCls],
                        [vpdLabel, vpdCls],
                        [wb.depletion_mm > wb.raw_mm ? `Water Short: ${Math.round(wb.depletion_mm)} mm` : "Soil Moisture OK", wb.depletion_mm > wb.raw_mm ? "warn" : ""],
                        [`Full Soil Capacity: ${fcPct}%`, ""],
                    ].forEach(([txt, cls]) => {
                        const chip = document.createElement("span");
                        chip.className = `wb-chip${cls ? " " + cls : ""}`;
                        chip.textContent = txt;
                        wbDiv.appendChild(chip);
                    });
                }

                if (c.data_quality) {
                    const dq = c.data_quality;
                    const dqCls = dq.stale_observation || dq.confidence_level === "Low" ? "warn" : "";
                    const dqText = dq.stale_observation
                        ? `Confidence: ${dq.confidence_level} (${dq.days_since_observation}d old reading)`
                        : `Confidence: ${dq.confidence_level} (Demo ML + FAO-56)`;
                    const dqChip = document.createElement("span");
                    dqChip.className = `wb-chip${dqCls ? " " + dqCls : ""}`;
                    dqChip.textContent = dqText;
                    wbDiv.appendChild(dqChip);
                }

                const fieldActions = document.createElement("div");
                fieldActions.style.marginTop = "10px";
                fieldActions.style.display = "flex";
                fieldActions.style.gap = "8px";
                fieldActions.style.alignItems = "center";
                const stageSel = document.createElement("select");
                stageSel.style.padding = "4px 8px";
                stageSel.style.borderRadius = "6px";
                stageSel.style.border = "1px solid var(--border)";
                ["Vegetative", "Flowering", "Fruiting", "Maturity"].forEach((st) => {
                    const op = document.createElement("option");
                    op.value = st;
                    op.textContent = `Stage: ${trTerm(st)}`;
                    if (st === c.growth_stage) op.selected = true;
                    stageSel.appendChild(op);
                });
                stageSel.addEventListener("change", async () => {
                    try {
                        const r = await apiFetch(`${API_URL}/api/fields/${c.field_id}`, {
                            method: "PUT",
                            headers: { "Content-Type": "application/json" },
                            body: JSON.stringify({ growth_stage: stageSel.value }),
                        });
                        if (!r.ok) throw new Error("Failed to update stage");
                        await loadAllData();
                        await openAnalyzePage(c.field_id, state.previousRoute || "village", farmer.farmer_id, true);
                    } catch (err) {
                        setError(err.message);
                    }
                });
                const delFieldBtn = document.createElement("button");
                delFieldBtn.type = "button";
                delFieldBtn.className = "btn-outline";
                delFieldBtn.style.fontSize = "12px";
                delFieldBtn.style.padding = "4px 10px";
                delFieldBtn.textContent = "Delete Plot";
                delFieldBtn.addEventListener("click", async () => {
                    if (!confirm(`Delete plot ${c.field_code} (${c.crop_type})?`)) return;
                    try {
                        const r = await apiFetch(`${API_URL}/api/fields/${c.field_id}`, { method: "DELETE" });
                        if (!r.ok) throw new Error("Failed to delete plot");
                        await loadAllData();
                        await openAnalyzePage(null, state.previousRoute || "village", farmer.farmer_id, true);
                    } catch (err) {
                        setError(err.message);
                    }
                });
                fieldActions.append(stageSel, delFieldBtn);

                details.append(secInfo, wbDiv, reasons, fieldActions);
                card.append(head, kv, actionLine, details);
                cropsGrid.appendChild(card);
            });
        }

        // C. Crop-Wise Irrigation Priority
        const prioBody = $("analyzePriorityBody");
        prioBody.innerHTML = "";
        if (crops.length) {
            const first = crops[0];
            if (first.data_complete) {
                $("analyzePriorityBanner").textContent =
                    `Needs Water First: ${first.crop_type} (${first.field_code}, ${first.growth_stage}) — ` +
                    `Priority #1 (${first.priority_tier}, urgency score ${first.irrigation_priority_score}/100). ` +
                    `Reason: ${(first.diagnostic_notes && first.diagnostic_notes[0]) || first.recommended_action}`;
            } else {
                $("analyzePriorityBanner").textContent =
                    `Field verification required: ${first.crop_type} (${first.field_code}) has missing data (${first.missing_fields.join(", ")}).`;
            }

            crops.forEach((c) => {
                const tr = document.createElement("tr");
                const tdRank = document.createElement("td"); tdRank.textContent = `#${c.farmer_crop_priority}`;
                const tdCrop = document.createElement("td"); tdCrop.textContent = c.crop_type;
                const tdFld = document.createElement("td"); tdFld.textContent = `${c.field_code} (${c.field_name})`;
                const tdStg = document.createElement("td"); tdStg.textContent = _fmtVal(c.growth_stage);
                const tdRisk = document.createElement("td"); tdRisk.textContent = c.predicted_stress_index !== null ? c.predicted_stress_index.toFixed(3) : "Unavailable";
                const tdLvl = document.createElement("td"); tdLvl.appendChild(stressBadge(c.stress_display));
                const tdSm = document.createElement("td"); tdSm.textContent = _fmtVal(c.soil_moisture_m3_m3, " m³/m³", 3);
                const tdUrg = document.createElement("td");
                tdUrg.appendChild(stressBadge(
                    c.irrigation_priority_score !== null ? `${c.priority_tier} (${c.irrigation_priority_score}/100)` : c.priority_tier
                ));
                tr.append(tdRank, tdCrop, tdFld, tdStg, tdRisk, tdLvl, tdSm, tdUrg);
                prioBody.appendChild(tr);
            });
        } else {
            $("analyzePriorityBanner").textContent = "No crops available to rank.";
        }

        // D. Water Allocation Recommendation
        const allocBanner = $("analyzeAllocationBanner");
        const allocBody = $("analyzeAllocationBody");
        allocBody.innerHTML = "";
        if (alloc.calculable && alloc.items?.length) {
            allocBanner.textContent = `${alloc.allocation_label}. ${alloc.note}`;
            const palette = ["#1b4332", "#2d6a4f", "#d97706", "#0284c7", "#dc2626", "#6d28d9"];
            renderChart("analyzeChartAllocation", {
                type: "doughnut",
                data: {
                    labels: alloc.items.map((x) => `${x.crop_type} (${x.allocation_pct}%)`),
                    datasets: [{
                        data: alloc.items.map((x) => x.allocation_pct),
                        backgroundColor: alloc.items.map((_, idx) => palette[idx % palette.length]),
                        borderWidth: 1
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: { legend: { position: "bottom" } }
                }
            });

            alloc.items.forEach((x) => {
                const tr = document.createElement("tr");
                const cropObj = crops.find((c) => c.field_id === x.field_id);
                const savedTxt = cropObj?.water_recommendation?.rain_saved_m3 > 0
                    ? ` (Saved ${cropObj.water_recommendation.rain_saved_m3} m³ from rain)`
                    : "";
                const waterStr = x.recommended_water_m3 !== null
                    ? `Net: ${x.recommended_water_m3} m³ (${x.recommended_water_litres.toLocaleString()} L)` +
                      (x.gross_water_m3 !== null ? ` | Gross: ${x.gross_water_m3} m³` : "") +
                      savedTxt
                    : "Unavailable";
                [
                    `${x.crop_type} (${x.field_code})`,
                    `${x.area_acres} ac`,
                    `${x.allocation_pct}%`,
                    waterStr,
                    x.rationale
                ].forEach((val) => {
                    const td = document.createElement("td");
                    td.textContent = val;
                    tr.appendChild(td);
                });
                allocBody.appendChild(tr);
            });
        } else {
            destroyChart("analyzeChartAllocation");
            allocBanner.textContent = alloc.reason || "Water allocation cannot be calculated due to incomplete data.";
            const tr = document.createElement("tr");
            tr.innerHTML = `<td colspan="5" class="empty-state">${alloc.reason || "Allocation unavailable"}</td>`;
            allocBody.appendChild(tr);
        }

        // E. 24-Hour Rainfall Forecast & Advisory
        const rainMeta = $("analyzeRainfallMeta");
        rainMeta.innerHTML = "";
        const rainAdv = $("analyzeRainfallAdvisory");
        rainAdv.className = "action-banner mt-16";

        if (weather.available) {
            [
                ["Rainfall Expected (24h)", weather.rainfall_expected ? "Yes" : "No"],
                ["Expected Rainfall", `${weather.expected_rainfall_mm} mm`],
                ["Forecast Period", weather.forecast_period || "N/A"],
                ["Forecast Confidence", weather.confidence_pct !== null ? `${weather.confidence_pct}%` : "Not provided"],
                ["Weather Provider", weather.provider || "Open-Meteo"],
                ["Updated At", weather.updated_at || "Just now"]
            ].forEach(([k, v]) => {
                const item = document.createElement("div");
                item.className = "kv-item";
                const sp = document.createElement("span"); sp.textContent = k;
                const st = document.createElement("strong"); st.textContent = v;
                item.append(sp, st);
                rainMeta.appendChild(item);
            });
            if (weather.postpone_irrigation) {
                rainAdv.classList.add("advisory-postpone");
            }
            rainAdv.textContent = weather.advisory + (weather.advisory_detail ? ` (${weather.advisory_detail})` : "");
        } else {
            [
                ["Forecast Status", "Weather forecast unavailable"],
                ["Rainfall Expected (24h)", "Unavailable"],
                ["Expected Rainfall", "Unavailable"],
                ["Weather Provider", weather.provider || "Open-Meteo"]
            ].forEach(([k, v]) => {
                const item = document.createElement("div");
                item.className = "kv-item";
                const sp = document.createElement("span"); sp.textContent = k;
                const st = document.createElement("strong"); st.textContent = v;
                item.append(sp, st);
                rainMeta.appendChild(item);
            });
            rainAdv.classList.add("advisory-unavailable");
            rainAdv.textContent = weather.advisory || "Weather forecast unavailable.";
        }

        // F. Recommended Irrigation Method per Crop
        const methodsGrid = $("analyzeMethodsGrid");
        methodsGrid.innerHTML = "";
        methods.forEach((m) => {
            const card = document.createElement("div");
            card.className = "crop-analysis-card";
            const head = document.createElement("div");
            head.className = "farmer-card-head";
            const left = document.createElement("div");
            const title = document.createElement("div");
            title.className = "farmer-name";
            title.textContent = `${m.crop_type} (${m.field_code})`;
            const sub = document.createElement("div");
            sub.className = "farmer-ids";
            sub.textContent = `Current setup: ${m.current_infrastructure}`;
            left.append(title, sub);
            head.append(left, stressBadge(m.recommended_method));

            const bodyDiv = document.createElement("div");
            bodyDiv.style.fontSize = "13px";
            [
                ["Why Suitable:", m.why_suitable],
                ["Precautions:", m.precautions],
                ["Field Practicality:", m.practicality]
            ].forEach(([lbl, txt], idx) => {
                const row = document.createElement("div");
                if (idx > 0) row.style.marginTop = "4px";
                const strong = document.createElement("strong");
                strong.textContent = lbl + " ";
                row.append(strong, document.createTextNode(txt));
                bodyDiv.appendChild(row);
            });

            card.append(head, bodyDiv);
            if (m.tutorial && m.tutorial.url) {
                const tutRow = document.createElement("div");
                tutRow.style.marginTop = "10px";
                const a = document.createElement("a");
                a.href = m.tutorial.url;
                a.target = "_blank";
                a.rel = "noopener noreferrer";
                a.className = "btn-outline";
                a.style.display = "inline-flex";
                a.style.alignItems = "center";
                a.style.gap = "6px";
                a.style.fontSize = "12.5px";
                a.style.padding = "5px 10px";
                a.style.textDecoration = "none";
                a.textContent = `▶ Watch Tutorial: ${m.tutorial.title}`;
                tutRow.appendChild(a);
                card.appendChild(tutRow);
            }
            methodsGrid.appendChild(card);
        });

        // G. Final Action Plan
        const planList = $("analyzeActionPlan");
        planList.innerHTML = "";
        plan.forEach((step) => {
            const li = document.createElement("li");
            li.textContent = step;
            planList.appendChild(li);
        });

        // H & I. Populate Decision Log & New Observation Plot Selectors
        populateAnalyzeDecisionAndObsControls(crops);

        // Historical Trend for Selected Crop (or Primary Crop)
        const targetCrop = crops.find((c) => c.is_selected_field) || crops[0];
        const hist = targetCrop?.history || [];
        const histChron = [...hist].reverse();
        renderChart("analyzeChartHistory", {
            type: "line",
            data: {
                labels: histChron.map((h) => h.observation_date),
                datasets: [
                    {
                        label: `${targetCrop?.crop_type || "Crop"} Stress Score (0-1)`,
                        data: histChron.map((h) => h.predicted_stress_index),
                        borderColor: "#dc2626",
                        tension: 0.2
                    },
                    {
                        label: "Soil Moisture (m³/m³)",
                        data: histChron.map((h) => h.soil_moisture_m3_m3),
                        borderColor: "#1d4ed8",
                        tension: 0.2
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: { y: { beginAtZero: true, suggestedMax: 1 } },
                plugins: { legend: { position: "bottom" } }
            }
        });

        const hBody = $("analyzeHistoryBody");
        hBody.innerHTML = "";
        if (!hist.length) {
            hBody.innerHTML = '<tr><td colspan="9" class="empty-state">No historical observations recorded for this plot.</td></tr>';
        } else {
            hist.forEach((h) => {
                const tr = document.createElement("tr");
                [
                    h.observation_date,
                    _fmtVal(h.soil_moisture_m3_m3, " m³/m³", 3),
                    _fmtVal(h.air_temperature_c, " °C", 1),
                    _fmtVal(h.relative_humidity_pct, "%", 0),
                    _fmtVal(h.rainfall_mm_day, " mm", 2),
                    h.et0_mm_day !== null ? `${h.et0_mm_day.toFixed(2)} / ${_fmtVal(h.actual_et_mm_day, "", 2)}` : "Unavailable",
                    _fmtVal(h.ndvi, "", 3),
                    h.stress_display ? `${h.stress_display} (${_fmtVal(h.predicted_stress_index, "", 3)})` : "Unavailable",
                    h.irrigation_priority_score !== null ? `${h.irrigation_priority_score}/100` : "Unavailable"
                ].forEach((val) => {
                    const td = document.createElement("td");
                    td.textContent = val;
                    tr.appendChild(td);
                });
                hBody.appendChild(tr);
            });
        }
    } catch (err) {
        setError(err.message);
    } finally {
        setLoading(false);
    }
}

$("analyzeBackBtn").addEventListener("click", () => {
    showPage(state.previousRoute || "village");
});

function populateAnalyzeDecisionAndObsControls(crops) {
    const decSel = $("decisionFieldSelect");
    const obsSel = $("newObsFieldSelect");
    const histList = $("decisionHistoryList");
    const fb = $("decisionFeedback");
    if (fb) fb.textContent = "";
    if (!decSel || !obsSel || !histList) return;

    decSel.innerHTML = "";
    obsSel.innerHTML = "";
    crops.forEach((c) => {
        const label = `${c.crop_type} (${c.field_code} — ${c.field_name})`;
        const o1 = document.createElement("option");
        o1.value = c.field_id;
        o1.textContent = label;
        decSel.appendChild(o1);

        const o2 = document.createElement("option");
        o2.value = c.field_id;
        o2.textContent = label;
        obsSel.appendChild(o2);
    });

    const selected = crops.find((c) => c.is_selected_field) || crops[0];
    if (selected) {
        decSel.value = String(selected.field_id);
        obsSel.value = String(selected.field_id);
        const recWater = selected.water_recommendation?.calculable ? selected.water_recommendation.water_m3 : "";
        if ($("decisionAppliedWater")) $("decisionAppliedWater").value = recWater;
    }

    histList.innerHTML = "";
    const allDecs = [];
    crops.forEach((c) => {
        (c.decisions || []).forEach((d) => {
            allDecs.push({ ...d, crop_label: `${c.crop_type} (${c.field_code})` });
        });
    });
    allDecs.sort((a, b) => b.decision_id - a.decision_id);

    if (!allDecs.length) {
        const empty = document.createElement("div");
        empty.className = "muted-text";
        empty.textContent = "No irrigation decisions logged yet for this farmer's plots.";
        histList.appendChild(empty);
        return;
    }

    allDecs.slice(0, 8).forEach((d) => {
        const item = document.createElement("div");
        item.className = "decision-item";
        const left = document.createElement("div");
        const strong = document.createElement("strong");
        strong.textContent = `${d.crop_label} — ${d.decision_status}`;
        const meta = document.createElement("span");
        const appliedTxt = d.applied_water_m3 !== null && d.applied_water_m3 !== undefined ? ` | Applied: ${d.applied_water_m3} m³` : "";
        const followTxt = d.follow_up_date ? ` | Follow-up: ${d.follow_up_date}` : "";
        const noteTxt = d.officer_notes ? ` | Note: ${d.officer_notes}` : "";
        meta.textContent = `${appliedTxt}${followTxt}${noteTxt}`;
        left.append(strong, meta);

        const right = document.createElement("span");
        right.className = "muted-text";
        right.textContent = d.decided_at || "";
        item.append(left, right);
        histList.appendChild(item);
    });
}

if ($("decisionForm")) {
    $("decisionForm").addEventListener("submit", async (e) => {
        e.preventDefault();
        const fieldId = Number($("decisionFieldSelect").value);
        const status = $("decisionStatusSelect").value;
        const appliedRaw = $("decisionAppliedWater").value;
        const notes = ($("decisionNotes").value || "").trim();
        const followUpDate = $("decisionFollowUpDate") ? $("decisionFollowUpDate").value : "";
        const crop = state.currentAnalysis?.crops?.find((c) => c.field_id === fieldId);
        const recWater = crop?.water_recommendation?.calculable ? crop.water_recommendation.water_m3 : null;

        const btn = $("saveDecisionBtn");
        btn.disabled = true;
        btn.textContent = "Saving Decision...";
        try {
            const res = await apiFetch(`${API_URL}/api/fields/${fieldId}/decisions`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    decision_status: status,
                    recommended_water_m3: recWater,
                    applied_water_m3: appliedRaw !== "" ? Number(appliedRaw) : null,
                    officer_notes: notes || null,
                    follow_up_date: followUpDate || null,
                }),
            });
            const data = await res.json();
            if (!res.ok) throw new Error(data.detail || "Failed to save decision");
            $("decisionNotes").value = "";
            if ($("decisionFeedback")) $("decisionFeedback").textContent = data.message;
            await openAnalyzePage(fieldId, state.previousRoute || "village", state.currentAnalysis?.farmer?.farmer_id);
        } catch (err) {
            setError(err.message);
        } finally {
            btn.disabled = false;
            btn.textContent = "Save Irrigation Decision";
        }
    });
}

if ($("toggleNewObsBtn") && $("newObsForm")) {
    $("toggleNewObsBtn").addEventListener("click", () => {
        $("newObsForm").classList.toggle("hidden");
    });

    $("newObsForm").addEventListener("submit", async (e) => {
        e.preventDefault();
        const fd = new FormData(e.target);
        const fieldId = Number(fd.get("field_id"));
        const btn = $("saveNewObsBtn");
        btn.disabled = true;
        btn.textContent = "Analyzing...";
        setError("");
        try {
            const payload = {
                soil_moisture_m3_m3: Number(fd.get("soil_moisture_m3_m3")),
                soil_temperature_c: Number(fd.get("soil_temperature_c")),
                air_temperature_c: Number(fd.get("air_temperature_c")),
                relative_humidity_pct: Number(fd.get("relative_humidity_pct")),
                rainfall_mm_day: Number(fd.get("rainfall_mm_day")),
                et0_mm_day: Number(fd.get("et0_mm_day")),
                actual_et_mm_day: Number(fd.get("actual_et_mm_day")),
                ndvi: Number(fd.get("ndvi")),
                soil_ph: 6.9,
                soil_organic_carbon_pct: 0.65,
                nitrogen_kg_ha: 210,
                phosphorus_kg_ha: 28,
                potassium_kg_ha: 250,
                electrical_conductivity_ds_m: 0.75,
                irrigated_in_last_7_days: fd.get("irrigated_in_last_7_days") === "true",
            };
            const res = await apiFetch(`${API_URL}/api/fields/${fieldId}/observations`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload),
            });
            const data = await res.json();
            if (!res.ok) throw new Error(data.detail || "Failed to save observation");
            $("newObsForm").classList.add("hidden");
            await loadAllData();
            await openAnalyzePage(fieldId, state.previousRoute || "village", state.currentAnalysis?.farmer?.farmer_id);
        } catch (err) {
            setError(err.message);
        } finally {
            btn.disabled = false;
            btn.textContent = "Save Observation & Re-Analyze";
        }
    });
}

// ==========================================
// 3. SUMMARY BUTTON – PRIORITISED RISKY FARMERS
// ==========================================

function renderSummaryPage() {
    if (!state.dashboard) return;
    const vilFilter = $("summaryVillageFilter").value;
    let rows = state.dashboard.field_records;
    if (vilFilter) {
        rows = rows.filter((r) => String(r.village_id) === String(vilFilter));
        const vObj = state.filtersMeta?.villages?.find((v) => String(v.village_id) === String(vilFilter));
        if ($("summarySubtitle") && vObj) {
            $("summarySubtitle").textContent = `Showing farmers in ${vObj.village_name} village (${vObj.mandal_name} mandal) only, from most urgent to least urgent.`;
        }
    } else if ($("summarySubtitle")) {
        $("summarySubtitle").textContent = "Showing farmers from all villages, from most urgent to least urgent.";
    }

    const highCnt = rows.filter((r) => r.priority_tier === "High Priority").length;
    const medCnt = rows.filter((r) => r.priority_tier === "Medium Priority").length;
    const lowCnt = rows.filter((r) => r.priority_tier === "Low Priority").length;
    $("sumHighCnt").textContent = highCnt;
    $("sumMedCnt").textContent = medCnt;
    $("sumLowCnt").textContent = lowCnt;

    if (state.summaryTier !== "ALL") {
        rows = rows.filter((r) => r.priority_tier === state.summaryTier);
    }

    const container = $("summaryListContainer");
    container.innerHTML = "";
    if (!rows.length) {
        const empty = document.createElement("div");
        empty.className = "empty-state";
        empty.textContent = "No farmers match the selected priority tier and village.";
        container.appendChild(empty);
        return;
    }

    rows.forEach((r) => {
        const card = document.createElement("div");
        const tierCls =
            r.priority_tier === "High Priority" ? "tier-high" :
            r.priority_tier === "Medium Priority" ? "tier-medium" : "";
        card.className = `summary-row-card ${tierCls}`;

        const left = document.createElement("div");
        const title = document.createElement("div");
        title.className = "farmer-name";
        title.textContent = `#${r.urgency_rank} ${r.farmer_name} (${r.farmer_code})`;
        const sub = document.createElement("div");
        sub.className = "farmer-ids";
        sub.textContent = `${r.field_code} • ${r.village_name} • ${r.crop_type} (${r.growth_stage}) • Tel: ${r.phone}`;
        const badges = document.createElement("div");
        badges.style.marginTop = "6px";
        badges.style.display = "flex";
        badges.style.gap = "6px";
        badges.style.flexWrap = "wrap";
        badges.append(
            stressBadge(`${r.priority_tier} (${r.irrigation_priority_score}/100)`),
            stressBadge(`${r.stress_display} Stress (${r.predicted_stress_index.toFixed(2)})`)
        );
        left.append(title, sub, badges);

        const mid = document.createElement("div");
        mid.style.fontSize = "13px";
        const rsn = document.createElement("div");
        rsn.innerHTML = `<strong>Reason:</strong> `;
        rsn.appendChild(document.createTextNode(r.prioritisation_reason));
        const act = document.createElement("div");
        act.style.marginTop = "4px";
        act.innerHTML = `<strong>Recommended Action:</strong> `;
        const waterTxt = r.water_recommendation?.calculable
            ? ` (Est. ${r.water_recommendation.water_m3} m³ / ${r.water_recommendation.water_litres.toLocaleString()} L)`
            : "";
        act.appendChild(document.createTextNode(r.recommended_action + waterTxt));
        mid.append(rsn, act);

        const right = document.createElement("div");
        const sumBtn = document.createElement("button");
        sumBtn.type = "button";
        sumBtn.className = "btn-summary-row";
        sumBtn.textContent = t("btn_summary_row");
        sumBtn.addEventListener("click", () => openSimpleFarmerSummary(r.farmer_id, r.field_id));

        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn-primary";
        btn.textContent = t("btn_analyze_row");
        btn.addEventListener("click", () => openAnalyzePage(r.field_id, "summary", r.farmer_id));
        right.append(sumBtn, btn);

        card.append(left, mid, right);
        container.appendChild(card);
    });
}

$("openSummaryBtn").addEventListener("click", () => {
    // Sync village filter so selecting a village shows only that village's farmers
    if ($("voVillageFilter") && $("summaryVillageFilter")) {
        $("summaryVillageFilter").value = $("voVillageFilter").value;
    }
    renderSummaryPage();
    showPage("summary");
});

let _modalTargetFarmerId = null;
let _modalTargetFieldId = null;

function closeFarmerSummaryModal() {
    if ($("farmerSummaryModalBackdrop")) {
        $("farmerSummaryModalBackdrop").classList.add("hidden");
    }
    document.body.classList.remove("modal-open");
}

async function openSimpleFarmerSummary(farmerId, fieldId) {
    setLoading(true);
    setError("");
    try {
        const qs = `?lang=${state.lang}${fieldId ? `&field_id=${fieldId}` : ""}`;
        const res = await apiFetch(`${API_URL}/api/farmers/${farmerId}/analysis${qs}`);
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Could not load farmer summary");

        const farmer = data.farmer || {};
        const crops = data.crops || [];
        const simple = data.simple_summary || {};
        _modalTargetFarmerId = farmerId;
        _modalTargetFieldId = fieldId || crops[0]?.field_id || null;

        $("modalSumTitle").textContent = `${farmer.farmer_name} (${farmer.farmer_code})`;
        $("modalSumHeadline").textContent = `${trTerm(farmer.village_name)} • ${trTerm(farmer.mandal_name)} • ${farmer.phone || "N/A"}`;

        const kpiBox = $("modalSumKpis");
        if (kpiBox) {
            kpiBox.innerHTML = "";
            const top = crops[0];
            [
                ["Area", `${farmer.total_cultivated_area_acres} ac`],
                ["Plots", `${crops.length}`],
                ["Crops", `${farmer.number_of_crops}`],
                ["Top Priority", top ? trTerm(top.priority_tier) : "N/A"],
            ].forEach(([lbl, val]) => {
                const d = document.createElement("div");
                d.className = "modal-kpi";
                const sp = document.createElement("span"); sp.textContent = lbl;
                const st = document.createElement("strong"); st.textContent = val;
                d.append(sp, st);
                kpiBox.appendChild(d);
            });
        }

        const cList = $("modalSumCropsList");
        if (cList) {
            cList.innerHTML = "";
            if (!crops.length) {
                const empty = document.createElement("div");
                empty.className = "muted-text";
                empty.textContent = "No crops recorded yet for this farmer.";
                cList.appendChild(empty);
            } else {
                crops.forEach((c) => {
                    const row = document.createElement("div");
                    row.className = "modal-crop-row";
                    const left = document.createElement("div");
                    const smPct = c.soil_moisture_m3_m3 !== null ? `${(c.soil_moisture_m3_m3 * 100).toFixed(1)}%` : "N/A";
                    left.innerHTML = `<strong>#${c.farmer_crop_priority} ${trTerm(c.crop_type)}</strong> <span class="muted-text">(${c.field_code} • ${trTerm(c.growth_stage)} • Soil ${smPct})</span><div class="muted-text" style="font-size:12px;margin-top:2px;">${c.recommended_action || ""}</div>`;
                    const right = stressBadge(trTerm(c.stress_display));
                    row.append(left, right);
                    cList.appendChild(row);
                });
            }
        }

        $("modalSumOverview").textContent = simple.overview_text || "";
        const ul = $("modalSumCrops");
        ul.innerHTML = "";
        (simple.crop_summaries || []).forEach((line) => {
            const li = document.createElement("li");
            li.textContent = line;
            ul.appendChild(li);
        });

        $("modalSumWeather").textContent = simple.weather_text || "";
        $("modalSumNextStep").textContent = simple.next_step || simple.headline || "";
        $("farmerSummaryModalBackdrop").classList.remove("hidden");
        document.body.classList.add("modal-open");
    } catch (err) {
        setError(err.message);
    } finally {
        setLoading(false);
    }
}

document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
        closeFarmerSummaryModal();
        closeDrawer();
    }
});

if ($("modalCloseBtn")) $("modalCloseBtn").addEventListener("click", closeFarmerSummaryModal);
if ($("modalDoneBtn")) $("modalDoneBtn").addEventListener("click", closeFarmerSummaryModal);
if ($("farmerSummaryModalBackdrop")) {
    $("farmerSummaryModalBackdrop").addEventListener("click", (e) => {
        if (e.target.id === "farmerSummaryModalBackdrop") closeFarmerSummaryModal();
    });
}
if ($("modalOpenAnalyzeBtn")) {
    $("modalOpenAnalyzeBtn").addEventListener("click", () => {
        closeFarmerSummaryModal();
        if (_modalTargetFieldId || _modalTargetFarmerId) {
            openAnalyzePage(_modalTargetFieldId, state.currentRoute || "village", _modalTargetFarmerId);
        }
    });
}
$("summaryBackBtn").addEventListener("click", () => showPage("village"));
$("summaryVillageFilter").addEventListener("change", renderSummaryPage);

document.querySelectorAll(".tier-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
        document.querySelectorAll(".tier-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        state.summaryTier = btn.dataset.tier;
        renderSummaryPage();
    });
});

// ==========================================
// 4. ADD NEW FARMER PAGE
// ==========================================

$("openAddFarmerBtn").addEventListener("click", () => {
    $("addFarmerResult").classList.add("hidden");
    populateExistingFarmerSelect();
    showPage("add-farmer");
});
$("addFarmerBackBtn").addEventListener("click", () => showPage("village"));

if ($("addExistingFarmerSelect")) {
    $("addExistingFarmerSelect").addEventListener("change", (e) => {
        const fid = e.target.value;
        const nameInp = $("addFarmerNameInput");
        const phoneInp = $("addFarmerPhoneInput");
        const vilSel = $("addVillageSelect");
        if (!fid) {
            nameInp.readOnly = false;
            phoneInp.readOnly = false;
            nameInp.value = "";
            phoneInp.value = "";
            return;
        }
        const farmer = state.dashboard?.farmer_directory?.find((f) => String(f.farmer_id) === String(fid));
        if (farmer) {
            nameInp.value = farmer.farmer_name;
            phoneInp.value = farmer.phone;
            vilSel.value = String(farmer.village_id);
            nameInp.readOnly = true;
            phoneInp.readOnly = true;
        }
    });
}

$("addFarmerForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const existingFid = fd.get("existing_farmer_id");
    const payload = {
        existing_farmer_id: existingFid ? Number(existingFid) : null,
        farmer_name: fd.get("farmer_name").trim(),
        phone: fd.get("phone").trim(),
        village_id: Number(fd.get("village_id")),
        field_name: fd.get("field_name").trim(),
        area_acres: Number(fd.get("area_acres")),
        crop_type: fd.get("crop_type"),
        soil_type: fd.get("soil_type"),
        irrigation_method: fd.get("irrigation_method"),
        growth_stage: fd.get("growth_stage"),
        observation_date: fd.get("observation_date"),
        soil_moisture_m3_m3: Number(fd.get("soil_moisture_m3_m3")),
        soil_temperature_c: Number(fd.get("soil_temperature_c")),
        air_temperature_c: Number(fd.get("air_temperature_c")),
        relative_humidity_pct: Number(fd.get("relative_humidity_pct")),
        rainfall_mm_day: Number(fd.get("rainfall_mm_day")),
        et0_mm_day: Number(fd.get("et0_mm_day")),
        actual_et_mm_day: Number(fd.get("actual_et_mm_day")),
        ndvi: Number(fd.get("ndvi")),
        soil_ph: Number(fd.get("soil_ph")),
        soil_organic_carbon_pct: Number(fd.get("soil_organic_carbon_pct")),
        nitrogen_kg_ha: Number(fd.get("nitrogen_kg_ha")),
        phosphorus_kg_ha: Number(fd.get("phosphorus_kg_ha")),
        potassium_kg_ha: Number(fd.get("potassium_kg_ha")),
        electrical_conductivity_ds_m: Number(fd.get("electrical_conductivity_ds_m")),
        irrigated_in_last_7_days: fd.get("irrigated_in_last_7_days") === "true"
    };

    const btn = $("saveFarmerBtn");
    btn.disabled = true;
    btn.textContent = "Saving & Running ML Analysis...";
    setError("");

    try {
        const res = await apiFetch(`${API_URL}/api/farmers/register`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        const data = await res.json();
        if (!res.ok) {
            throw new Error(typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail));
        }

        e.target.reset();
        if ($("addFarmerNameInput")) $("addFarmerNameInput").readOnly = false;
        if ($("addFarmerPhoneInput")) $("addFarmerPhoneInput").readOnly = false;
        $("addObsDate").value = new Date().toISOString().slice(0, 10);
        state.lastRegisteredFarmerId = data.farmer_id;
        state.farmerPage = 1;
        if ($("voSortSelect")) $("voSortSelect").value = "newest";
        await loadAllData(true);

        const resBox = $("addFarmerResult");
        resBox.innerHTML = "";
        const h = document.createElement("h3");
        h.textContent = `Registered ${payload.farmer_name} (${data.farmer_code} / ${data.field_code})`;
        const p = document.createElement("p");
        p.style.marginBottom = "12px";
        p.textContent =
            `Initial ML Stress: ${data.stress_display} (${data.predicted_stress_index}) | ` +
            `Irrigation Priority: ${data.priority_tier} (${data.irrigation_priority_score}/100)`;

        const actions = document.createElement("div");
        actions.className = "toolbar-actions";
        const analyzeNowBtn = document.createElement("button");
        analyzeNowBtn.type = "button";
        analyzeNowBtn.className = "btn-primary";
        analyzeNowBtn.textContent = "Analyze New Farmer";
        analyzeNowBtn.addEventListener("click", () => openAnalyzePage(data.field_id, "village", data.farmer_id));

        const listBtn = document.createElement("button");
        listBtn.type = "button";
        listBtn.className = "btn-outline";
        listBtn.textContent = "Return to Farmer List";
        listBtn.addEventListener("click", () => showPage("village"));

        actions.append(analyzeNowBtn, listBtn);
        resBox.append(h, p, actions);
        resBox.classList.remove("hidden");
    } catch (err) {
        setError(err.message);
    } finally {
        btn.disabled = false;
        btn.textContent = "Save Farmer & Run ML Analysis";
    }
});

// ==========================================
// 5. MANDAL OFFICER PAGE
// ==========================================

async function renderMandalPage() {
    if (!state.dashboard) return;
    const selectedMandalId = $("mandalSelect").value;
    let url = `${API_URL}/api/dashboard`;
    if (selectedMandalId) url += `?mandal_id=${selectedMandalId}`;

    const res = await apiFetch(url);
    const data = await res.json();
    if (!res.ok) return;

    const s = data.summary;
    $("moVillages").textContent = s.total_villages;
    $("moFarmers").textContent = s.total_farmers;
    $("moFields").textContent = `${s.total_fields} (${s.total_cultivated_acres} ac)`;
    $("moHighPrio").textContent = s.high_priority_count;
    $("moStressSplit").textContent = `${s.high_stress_fields} / ${s.moderate_stress_fields} / ${s.low_stress_fields}`;

    const villages = data.charts.village_stress || [];
    renderChart("mandalChartStress", {
        type: "bar",
        data: {
            labels: villages.map((v) => v.village_name),
            datasets: [
                { label: "High Stress", data: villages.map((v) => v.high_stress), backgroundColor: "#dc2626" },
                { label: "Medium Stress", data: villages.map((v) => v.moderate_stress), backgroundColor: "#d97706" },
                { label: "Low Stress", data: villages.map((v) => v.low_stress), backgroundColor: "#2d6a4f" }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                x: { stacked: true },
                y: { stacked: true, beginAtZero: true, ticks: { precision: 0 } }
            },
            plugins: { legend: { position: "bottom" } }
        }
    });

    renderChart("mandalChartPriority", {
        type: "bar",
        data: {
            labels: villages.map((v) => v.village_name),
            datasets: [
                { label: "High-Priority Irrigation Cases", data: villages.map((v) => v.high_priority_cases), backgroundColor: "#b91c1c" },
                { label: "Avg Priority Score (/10)", data: villages.map((v) => Number((v.avg_priority_score / 10).toFixed(2))), backgroundColor: "#0284c7" }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: { y: { beginAtZero: true } },
            plugins: { legend: { position: "bottom" } }
        }
    });

    const vBody = $("mandalVillagesBody");
    vBody.innerHTML = "";
    if (!villages.length) {
        const tr = document.createElement("tr");
        tr.innerHTML = '<td colspan="11" class="empty-state">No village records found for this mandal.</td>';
        vBody.appendChild(tr);
        return;
    }

    villages.forEach((v) => {
        const tr = document.createElement("tr");
        tr.className = "clickable-row";
        tr.addEventListener("click", () => showVillageDrilldown(v, data.field_records));

        [
            v.village_name,
            v.mandal_name,
            v.total_farmers,
            v.total_fields,
            v.area_acres,
            v.high_stress,
            v.moderate_stress,
            v.low_stress,
            v.high_priority_cases,
            `${v.avg_soil_moisture.toFixed(3)} m³/m³`
        ].forEach((val) => {
            const td = document.createElement("td");
            td.textContent = val;
            tr.appendChild(td);
        });

        const tdBtn = document.createElement("td");
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn-outline";
        btn.textContent = "View Farmers";
        btn.addEventListener("click", (e) => {
            e.stopPropagation();
            showVillageDrilldown(v, data.field_records);
        });
        tdBtn.appendChild(btn);
        tr.appendChild(tdBtn);
        vBody.appendChild(tr);
    });

    const actBody = $("mandalActionsBody");
    if (actBody) {
        actBody.innerHTML = "";
        const actions = data.recent_officer_actions || [];
        if (!actions.length) {
            actBody.innerHTML = '<tr><td colspan="7" class="empty-state">No Village Officer field decisions logged yet.</td></tr>';
        } else {
            actions.forEach((a) => {
                const tr = document.createElement("tr");
                [
                    trTerm(a.village_name),
                    a.farmer_name,
                    `${trTerm(a.crop_type)} (${a.field_code})`,
                    a.decision_status,
                    a.applied_water_m3 !== null && a.applied_water_m3 !== undefined ? `${a.applied_water_m3} m³` : "—",
                    a.follow_up_date || "—",
                    a.officer_notes || "—",
                ].forEach((val) => {
                    const td = document.createElement("td");
                    td.textContent = val;
                    tr.appendChild(td);
                });
                actBody.appendChild(tr);
            });
        }
    }
}

function showVillageDrilldown(villageObj, records) {
    const panel = $("mandalVillageDrilldown");
    panel.classList.remove("hidden");
    state.selectedDrilldownVillageId = villageObj.village_id;
    $("drilldownTitle").textContent = `${villageObj.village_name} Village — Farmers & Field Analysis`;
    $("drilldownSub").textContent =
        `${villageObj.mandal_name} Mandal | ${villageObj.total_farmers} Farmer(s), ${villageObj.total_fields} Field(s), ${villageObj.high_priority_cases} High-Priority Case(s)`;

    const vRows = records.filter((r) => r.village_id === villageObj.village_id);
    const tbody = $("drilldownFarmersBody");
    tbody.innerHTML = "";
    vRows.forEach((r) => {
        const tr = document.createElement("tr");
        const tdF = document.createElement("td"); tdF.textContent = `${r.farmer_name} (${r.farmer_code})`;
        const tdFl = document.createElement("td"); tdFl.textContent = `${r.field_code} (${r.field_name})`;
        const tdC = document.createElement("td"); tdC.textContent = `${r.crop_type} • ${r.growth_stage}`;
        const tdA = document.createElement("td"); tdA.textContent = r.area_acres;
        const tdSm = document.createElement("td"); tdSm.textContent = `${r.soil_moisture_m3_m3.toFixed(3)} m³/m³`;
        const tdSt = document.createElement("td"); tdSt.appendChild(stressBadge(`${r.stress_display} (${r.predicted_stress_index.toFixed(2)})`));
        const tdPr = document.createElement("td"); tdPr.appendChild(stressBadge(`${r.priority_tier} (${r.irrigation_priority_score})`));
        const tdAct = document.createElement("td");
        const sumBtn = document.createElement("button");
        sumBtn.type = "button";
        sumBtn.className = "btn-summary-row";
        sumBtn.textContent = "Summary";
        sumBtn.addEventListener("click", () => openSimpleFarmerSummary(r.farmer_id, r.field_id));

        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn-primary";
        btn.textContent = "Analyze";
        btn.addEventListener("click", () => openAnalyzePage(r.field_id, "mandal", r.farmer_id));
        tdAct.append(sumBtn, btn);
        tr.append(tdF, tdFl, tdC, tdA, tdSm, tdSt, tdPr, tdAct);
        tbody.appendChild(tr);
    });

    panel.scrollIntoView({ behavior: "smooth" });
}

$("mandalSelect").addEventListener("change", () => {
    $("mandalVillageDrilldown").classList.add("hidden");
    renderMandalPage();
});

$("drilldownReportBtn").addEventListener("click", async () => {
    if (state.selectedDrilldownVillageId) {
        $("repTypeSelect").value = "village";
        $("repMandalSelect").value = "";
        populateReportVillages();
        $("repVillageSelect").value = String(state.selectedDrilldownVillageId);
    }
    showPage("reports");
    await loadReportsPage();
});

// ==========================================
// 6. REPORTS PAGE
// ==========================================

function populateReportVillages() {
    if (!state.filtersMeta) return;
    const mid = $("repMandalSelect").value;
    const vSel = $("repVillageSelect");
    const prev = vSel.value;
    const list = mid
        ? state.filtersMeta.villages.filter((v) => String(v.mandal_id) === String(mid))
        : state.filtersMeta.villages;

    vSel.innerHTML = '<option value="">All Villages</option>';
    list.forEach((v) => {
        const opt = document.createElement("option");
        opt.value = v.village_id;
        opt.textContent = `${v.village_name} (${v.mandal_name})`;
        vSel.appendChild(opt);
    });
    if (list.some((v) => String(v.village_id) === String(prev))) vSel.value = prev;
}

function buildReportQueryParams() {
    const p = new URLSearchParams();
    if ($("repMandalSelect").value) p.set("mandal_id", $("repMandalSelect").value);
    if ($("repVillageSelect").value) p.set("village_id", $("repVillageSelect").value);
    if ($("repCropSelect").value) p.set("crop_type", $("repCropSelect").value);
    if ($("repDateFrom").value) p.set("date_from", $("repDateFrom").value);
    if ($("repDateTo").value) p.set("date_to", $("repDateTo").value);
    return p;
}

async function loadReportsPage() {
    setLoading(true);
    setError("");
    try {
        const params = buildReportQueryParams();
        const res = await apiFetch(`${API_URL}/api/dashboard?${params.toString()}`);
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || "Failed to generate report");

        const repType = $("repTypeSelect").value;
        const insList = $("repInsightsList");
        insList.innerHTML = "";
        data.insights.forEach((txt) => {
            const li = document.createElement("li");
            li.textContent = txt;
            insList.appendChild(li);
        });

        // Dynamic Charts for selected report category
        const ch = data.charts;
        if (repType === "crop") {
            $("repChart1Title").textContent = "Crop-wise Stress Comparison";
            renderChart("repChart1", {
                type: "bar",
                data: {
                    labels: ch.crop_stress.map((c) => c.crop_type),
                    datasets: [
                        { label: "High", data: ch.crop_stress.map((c) => c.high_stress), backgroundColor: "#dc2626" },
                        { label: "Medium", data: ch.crop_stress.map((c) => c.moderate_stress), backgroundColor: "#d97706" },
                        { label: "Low", data: ch.crop_stress.map((c) => c.low_stress), backgroundColor: "#2d6a4f" }
                    ]
                },
                options: { responsive: true, maintainAspectRatio: false, scales: { x: { stacked: true }, y: { stacked: true, beginAtZero: true } }, plugins: { legend: { position: "bottom" } } }
            });
        } else if (repType === "mandal") {
            $("repChart1Title").textContent = "Mandal-level Consolidated Stress Comparison";
            renderChart("repChart1", {
                type: "bar",
                data: {
                    labels: ch.mandal_stress.map((m) => m.mandal_name),
                    datasets: [
                        { label: "High", data: ch.mandal_stress.map((m) => m.high_stress), backgroundColor: "#dc2626" },
                        { label: "Medium", data: ch.mandal_stress.map((m) => m.moderate_stress), backgroundColor: "#d97706" },
                        { label: "Low", data: ch.mandal_stress.map((m) => m.low_stress), backgroundColor: "#2d6a4f" }
                    ]
                },
                options: { responsive: true, maintainAspectRatio: false, scales: { x: { stacked: true }, y: { stacked: true, beginAtZero: true } }, plugins: { legend: { position: "bottom" } } }
            });
        } else {
            $("repChart1Title").textContent = "Village-wise Crop Stress Comparison";
            renderChart("repChart1", {
                type: "bar",
                data: {
                    labels: ch.village_stress.map((v) => v.village_name),
                    datasets: [
                        { label: "High", data: ch.village_stress.map((v) => v.high_stress), backgroundColor: "#dc2626" },
                        { label: "Medium", data: ch.village_stress.map((v) => v.moderate_stress), backgroundColor: "#d97706" },
                        { label: "Low", data: ch.village_stress.map((v) => v.low_stress), backgroundColor: "#2d6a4f" }
                    ]
                },
                options: { responsive: true, maintainAspectRatio: false, scales: { x: { stacked: true }, y: { stacked: true, beginAtZero: true } }, plugins: { legend: { position: "bottom" } } }
            });
        }

        $("repChart2Title").textContent = "Irrigation Priority Distribution";
        renderChart("repChart2", {
            type: "doughnut",
            data: {
                labels: ["High Priority", "Medium Priority", "Low Priority"],
                datasets: [{
                    data: [
                        ch.priority_distribution["High Priority"] || 0,
                        ch.priority_distribution["Medium Priority"] || 0,
                        ch.priority_distribution["Low Priority"] || 0
                    ],
                    backgroundColor: ["#dc2626", "#d97706", "#2d6a4f"]
                }]
            },
            options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: "bottom" } } }
        });

        let rows = data.field_records;
        if (repType === "irrigation") {
            rows = rows.filter((r) => r.priority_tier === "High Priority");
        }
        $("repRowCount").textContent = `${rows.length} row(s)`;

        const tbody = $("repTableBody");
        tbody.innerHTML = "";
        if (!rows.length) {
            const tr = document.createElement("tr");
            tr.innerHTML = '<td colspan="10" class="empty-state">No records match the selected report filters.</td>';
            tbody.appendChild(tr);
            return;
        }

        rows.forEach((r) => {
            const tr = document.createElement("tr");
            const waterTxt = r.water_recommendation?.calculable
                ? `${r.water_recommendation.water_m3} m³ (${r.water_recommendation.water_litres.toLocaleString()} L)`
                : "Unavailable";
            [
                `#${r.urgency_rank}`,
                `${r.farmer_name} (${r.farmer_code})`,
                `${r.village_name} / ${r.mandal_name}`,
                r.field_code,
                `${r.crop_type} (${r.growth_stage})`,
                `${r.stress_display} (${r.predicted_stress_index.toFixed(2)})`,
                `${r.soil_moisture_m3_m3.toFixed(3)} m³/m³`,
                `${r.priority_tier} (${r.irrigation_priority_score})`,
                waterTxt,
                r.recommended_action
            ].forEach((val) => {
                const td = document.createElement("td");
                td.textContent = val;
                tr.appendChild(td);
            });
            tbody.appendChild(tr);
        });
    } catch (err) {
        setError(err.message);
    } finally {
        setLoading(false);
    }
}

async function exportReport(format) {
    const btn = format === "excel" ? $("exportExcelBtn") : $("exportPdfBtn");
    const orig = btn.textContent;
    btn.disabled = true;
    btn.textContent = format === "excel" ? "Exporting Excel..." : "Exporting PDF...";
    setError("");
    try {
        const params = buildReportQueryParams();
        params.set("report_type", $("repTypeSelect").value);
        params.set("export_format", format);

        const res = await apiFetch(`${API_URL}/api/reports/export?${params.toString()}`);
        if (!res.ok) throw new Error("Failed to export report");
        const blob = await res.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `gramdrishti_${$("repTypeSelect").value}_report.${format === "excel" ? "xlsx" : "pdf"}`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        window.URL.revokeObjectURL(url);
    } catch (err) {
        setError(err.message);
    } finally {
        btn.disabled = false;
        btn.textContent = orig;
    }
}

$("repMandalSelect").addEventListener("change", () => {
    populateReportVillages();
    loadReportsPage();
});
["repTypeSelect", "repVillageSelect", "repCropSelect", "repDateFrom", "repDateTo"].forEach((id) => {
    $(id).addEventListener("change", loadReportsPage);
});
$("exportPdfBtn").addEventListener("click", () => exportReport("pdf"));
$("exportExcelBtn").addEventListener("click", () => exportReport("excel"));

// ==========================================
// 7. OFFICER LOGIN, LOGOUT & SESSION STARTUP
// ==========================================

if ($("togglePasswordBtn") && $("loginPassword")) {
    $("togglePasswordBtn").addEventListener("click", () => {
        const inp = $("loginPassword");
        const isPw = inp.type === "password";
        inp.type = isPw ? "text" : "password";
        $("togglePasswordBtn").textContent = isPw ? "Hide" : "Show";
    });
}

if ($("forgotPasswordBtn")) {
    $("forgotPasswordBtn").addEventListener("click", async () => {
        const uname = ($("loginUsername")?.value || "").trim() || "your account";
        const msgEl = $("loginMessage");
        try {
            const res = await fetch(`${API_URL}/api/auth/forgot-password`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ username: uname }),
            });
            const data = await res.json();
            if (msgEl) {
                msgEl.textContent = data.message || "Contact your Mandal or District Administrator to reset your password.";
                msgEl.className = "login-msg info";
                msgEl.classList.remove("hidden");
            }
        } catch {
            if (msgEl) {
                msgEl.textContent = "Contact your Mandal or District Administrator to reset your password.";
                msgEl.className = "login-msg info";
                msgEl.classList.remove("hidden");
            }
        }
    });
}

if ($("demoUserBtn")) {
    $("demoUserBtn").addEventListener("click", async () => {
        const msgEl = $("loginMessage");
        const btn = $("demoUserBtn");
        if (msgEl) msgEl.classList.add("hidden");

        btn.disabled = true;
        btn.textContent = "Opening Demo User...";
        try {
            const res = await fetch(`${API_URL}/api/auth/demo-login`, { method: "POST" });
            const data = await res.json();
            if (!res.ok) {
                throw new Error(data.detail || "Demo login failed");
            }
            setAuthToken(data.access_token);
            applyOfficerSession(data.officer);
            const landing = data.officer.role === "mandal_officer" ? "mandal" : "village";
            showPage(landing);
            await loadAllData(true);
        } catch (err) {
            if (msgEl) {
                msgEl.textContent = err.message;
                msgEl.className = "login-msg";
                msgEl.classList.remove("hidden");
            }
        } finally {
            btn.disabled = false;
            btn.textContent = "Demo User";
        }
    });
}

if ($("loginForm")) {
    $("loginForm").addEventListener("submit", async (e) => {
        e.preventDefault();
        const username = ($("loginUsername").value || "").trim();
        const password = $("loginPassword").value || "";
        const msgEl = $("loginMessage");
        const btn = $("loginSubmitBtn");
        if (msgEl) msgEl.classList.add("hidden");

        btn.disabled = true;
        btn.textContent = "Signing in...";
        try {
            const res = await fetch(`${API_URL}/api/auth/login`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ username, password }),
            });
            const data = await res.json();
            if (!res.ok) {
                throw new Error(data.detail || "Login failed");
            }
            setAuthToken(data.access_token);
            applyOfficerSession(data.officer);
            $("loginPassword").value = "";
            const landing = data.officer.role === "mandal_officer" ? "mandal" : "village";
            showPage(landing);
            await loadAllData(true);
        } catch (err) {
            if (msgEl) {
                msgEl.textContent = err.message;
                msgEl.className = "login-msg";
                msgEl.classList.remove("hidden");
            }
        } finally {
            btn.disabled = false;
            btn.textContent = "Sign In";
        }
    });
}

async function performLogout() {
    try {
        if (getAuthToken()) {
            await apiFetch(`${API_URL}/api/auth/logout`, { method: "POST" });
        }
    } catch {
        // Ignore network errors on logout
    } finally {
        clearAuthSession("");
    }
}

if ($("logoutBtn")) $("logoutBtn").addEventListener("click", performLogout);
if ($("headerLogoutBtn")) $("headerLogoutBtn").addEventListener("click", performLogout);

async function initAuthSession() {
    applyTheme(state.theme);
    applyLanguage(state.lang);

    const token = getAuthToken();
    if (!token) {
        updateHomeHeroButton();
        showPage("home");
        return;
    }
    try {
        const res = await apiFetch(`${API_URL}/api/auth/me`);
        if (!res.ok) {
            clearAuthSession("");
            return;
        }
        const data = await res.json();
        applyOfficerSession(data.officer);
        const landing = data.officer.role === "mandal_officer" ? "mandal" : "village";
        showPage(landing);
        await loadAllData(true);
    } catch {
        clearAuthSession("");
    }
}

initAuthSession();
