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

