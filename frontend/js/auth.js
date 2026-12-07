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
