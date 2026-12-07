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
