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

