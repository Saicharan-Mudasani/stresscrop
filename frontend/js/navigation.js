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

