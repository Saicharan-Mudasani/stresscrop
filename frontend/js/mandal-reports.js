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

