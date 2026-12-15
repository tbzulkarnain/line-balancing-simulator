import json
import math
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Line Balancing Simulator", layout="wide")

# --- HEADER & VISITOR COUNTER DI UJUNG KANAN ATAS ---
col_title, col_vis = st.columns([4, 1])

with col_title:
    st.title("🏭 Production Line Balancing Simulator")
    st.caption("Real-time line simulation: Target Demand/Hour, FX Rate, Labor Cost in USD ($), & IE Metrics.")

with col_vis:
    st.markdown(
        """
        <div style="text-align: right; padding-top: 15px;">
            <span style="font-size: 11px; font-weight: bold; color: #555; display: block; margin-bottom: 2px;">VISITORS</span>
            <a href="https://www.hitwebcounter.com" target="_blank">
                <img src="https://hitwebcounter.com/counter/counter.php?page=19782811&style=0006&nbdigits=5&type=page&initCount=0" title="Counter Widget" alt="Visit counter For Websites" border="0" />
            </a>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.markdown("---")

# --- PRODUCTION PARAMETERS ---
st.markdown("### ⚙️ Production Line Parameters")
col_p1, col_p2, col_p3 = st.columns(3)
with col_p1:
    target_demand_per_hour = st.number_input("Target Production (Pairs/Hour)", value=300, step=5, key="input_demand_hour")
with col_p2:
    monthly_salary_idr = st.number_input("Monthly Salary per Operator (IDR)", value=5500000.0, step=100000.0, format="%.2f", key="input_monthly_salary_idr")
with col_p3:
    fx_rate = st.number_input("FX Rate (IDR to USD)", value=17000.0, step=100.0, format="%.2f", key="input_fx_rate")

takt_time_sec = 3600 / target_demand_per_hour if target_demand_per_hour > 0 else 0
st.info(f"⏱️ **Target Takt Time**: {takt_time_sec:.2f} s/pair | **Working Hours**: 173 Hours/Month | **FX**: 1 USD = Rp{fx_rate:,.0f}")

# --- STEP 1: SINGLE INPUT TABLE ---
st.markdown("---")
st.subheader("1. Process Input Data & Actual MP Configuration")
st.caption("Tekan Enter setelah mengubah nilai di tabel, lalu klik Apply & Update Animation di bawah. Bisa diedit berkali-kali tanpa refresh halaman.")

default_processes = [
    "st collar lining", "attach collar foam", "spray glue upper",
    "reverse collar lining", "st counter", "st edge upper",
    "punching", "insert lace"
]

if "line_data" not in st.session_state:
    st.session_state.line_data = pd.DataFrame({
        "Nama Proses": default_processes,
        "Cycle Time Base (s)": [25.0, 18.0, 20.0, 20.0, 30.0, 18.0, 25.0, 36.0],
        "Allowance (%)": [10.0] * len(default_processes),
        "Manual MP": [None] * len(default_processes),
    })

def build_display_df(base_df: pd.DataFrame, takt: float) -> pd.DataFrame:
    out = base_df.copy()
    if "Manual MP" not in out.columns:
        out["Manual MP"] = [None] * len(out)
    out["Cycle Time Base (s)"] = pd.to_numeric(out["Cycle Time Base (s)"], errors="coerce").fillna(1.0).clip(lower=0.1)
    out["Allowance (%)"] = pd.to_numeric(out["Allowance (%)"], errors="coerce").fillna(0.0).clip(lower=0.0, upper=100.0)
    out["Standard Time (s)"] = out["Cycle Time Base (s)"] * (1.0 + out["Allowance (%)"] / 100.0)
    out["Auto MP"] = out["Standard Time (s)"].apply(lambda st_val: max(1, math.ceil(st_val / takt)) if takt > 0 else 1)

    def _resolve_actual(r):
        m_val = r.get("Manual MP", None)
        if m_val is not None and not pd.isna(m_val):
            try:
                iv = int(float(m_val))
                if iv >= 1:
                    return iv
            except (ValueError, TypeError):
                pass
        return int(r["Auto MP"])

    out["Actual MP"] = out.apply(_resolve_actual, axis=1).astype(int)
    return out[["Nama Proses", "Cycle Time Base (s)", "Allowance (%)", "Standard Time (s)", "Auto MP", "Actual MP"]]

if "committed_df" not in st.session_state:
    st.session_state.committed_df = build_display_df(st.session_state.line_data, takt_time_sec)
if "sim_version" not in st.session_state:
    st.session_state.sim_version = 1

display_df = build_display_df(st.session_state.line_data, takt_time_sec)

with st.form("process_input_form", clear_on_submit=False):
    edited_df = st.data_editor(
        display_df,
        num_rows="dynamic",
        use_container_width=True,
        hide_index=True,
        column_config={
            "Nama Proses": st.column_config.TextColumn("Process Name", required=True),
            "Cycle Time Base (s)": st.column_config.NumberColumn("CT Base (s)", min_value=0.1, format="%.2f"),
            "Allowance (%)": st.column_config.NumberColumn("Allowance (%)", min_value=0.0, max_value=100.0, format="%.1f"),
            "Standard Time (s)": st.column_config.NumberColumn("Standard Time (s)", format="%.2f", disabled=True),
            "Auto MP": st.column_config.NumberColumn("Auto MP", format="%d", disabled=True),
            "Actual MP": st.column_config.NumberColumn("Actual MP (Adjustable)", min_value=1, step=1, format="%d", required=True),
        },
        key="single_input_table_form"
    )

    col_btn1, col_btn2 = st.columns([2, 1])
    with col_btn1:
        apply_clicked = st.form_submit_button("🚀 Apply & Update Animation", type="primary", use_container_width=True)
    with col_btn2:
        reset_mp_clicked = st.form_submit_button("↺ Reset Actual MP to Auto", use_container_width=True)

if apply_clicked or reset_mp_clicked:
    clean_df = edited_df.copy()
    clean_df["Nama Proses"] = clean_df["Nama Proses"].fillna("Unnamed Process").astype(str).str.strip()
    clean_df.loc[clean_df["Nama Proses"] == "", "Nama Proses"] = "Unnamed Process"
    clean_df["Cycle Time Base (s)"] = pd.to_numeric(clean_df["Cycle Time Base (s)"], errors="coerce").fillna(1.0).clip(lower=0.1)
    clean_df["Allowance (%)"] = pd.to_numeric(clean_df["Allowance (%)"], errors="coerce").fillna(0.0).clip(lower=0.0, upper=100.0)
    clean_df["Standard Time (s)"] = clean_df["Cycle Time Base (s)"] * (1.0 + clean_df["Allowance (%)"] / 100.0)
    clean_df["Auto MP"] = clean_df["Standard Time (s)"].apply(lambda st_val: max(1, math.ceil(st_val / takt_time_sec)) if takt_time_sec > 0 else 1)
    clean_df["Actual MP"] = pd.to_numeric(clean_df["Actual MP"], errors="coerce").fillna(clean_df["Auto MP"]).round().astype(int).clip(lower=1)

    if reset_mp_clicked:
        clean_df["Manual MP"] = [None] * len(clean_df)
        clean_df["Actual MP"] = clean_df["Auto MP"]
    else:
        clean_df["Manual MP"] = [
            int(act) if int(act) != int(auto) else None
            for act, auto in zip(clean_df["Actual MP"], clean_df["Auto MP"])
        ]

    st.session_state.line_data = clean_df[["Nama Proses", "Cycle Time Base (s)", "Allowance (%)", "Manual MP"]].copy()
    st.session_state.committed_df = clean_df.copy()
    st.session_state.sim_version += 1
    st.rerun()

df = st.session_state.committed_df.copy()
df["Standard Time (s)"] = df["Cycle Time Base (s)"] * (1.0 + df["Allowance (%)"] / 100.0)
sim_version = st.session_state.sim_version

if not df.empty and takt_time_sec > 0:
    df["Effective CT (s)"] = df["Standard Time (s)"] / df["Actual MP"]

    # 1. Manpower Utilization
    df["Theoretical MP"] = df["Standard Time (s)"] / takt_time_sec
    total_theo_mp = df["Theoretical MP"].sum()
    total_actual_mp = df["Actual MP"].sum()
    mp_utilization = (total_theo_mp / total_actual_mp) * 100 if total_actual_mp > 0 else 0

    # 2. Bottleneck & Line Efficiency
    max_ct = df["Effective CT (s)"].max()
    bottleneck_idx = df["Effective CT (s)"].idxmax()
    bottleneck_process = df.loc[bottleneck_idx, "Nama Proses"]

    total_effective_ct = df["Effective CT (s)"].sum()
    num_stations = len(df)
    line_efficiency = (total_effective_ct / (max_ct * num_stations)) * 100 if (max_ct * num_stations) > 0 else 0

    # 3. Labor Productivity & Labor Cost per Pair (in USD $)
    labor_productivity = target_demand_per_hour / total_actual_mp if total_actual_mp > 0 else 0

    monthly_working_hours = 173.0
    monthly_salary_usd = monthly_salary_idr / fx_rate if fx_rate > 0 else 0
    hourly_salary_usd = monthly_salary_usd / monthly_working_hours if monthly_working_hours > 0 else 0
    total_hourly_labor_cost_usd = total_actual_mp * hourly_salary_usd
    labor_cost_per_pair_usd = total_hourly_labor_cost_usd / target_demand_per_hour if target_demand_per_hour > 0 else 0

    # METRICS SUMMARY
    st.markdown("---")
    st.subheader("📊 Key Performance Indicators (KPIs)")

    row1_c1, row1_c2, row1_c3 = st.columns(3)
    row1_c1.metric("🎯 MP Utilization", f"{mp_utilization:.1f}%")
    row1_c2.metric("📊 Line Efficiency", f"{line_efficiency:.1f}%")
    row1_c3.metric("🚨 Bottleneck", f"{bottleneck_process}", delta=f"{max_ct:.1f} s/pair", delta_color="inverse")

    row2_c1, row2_c2, row2_c3 = st.columns(3)
    row2_c1.metric("👥 Total Manpower", f"{total_actual_mp} Persons")
    row2_c2.metric("⚡ Labor Productivity", f"{labor_productivity:.1f} Pairs/P/H")
    row2_c3.metric("💰 Labor Cost / Pair", f"${labor_cost_per_pair_usd:,.2f} USD")

    # --- STEP 2: CANVAS ANIMATION ---
    st.markdown("---")
    st.subheader("2. 🎬 Shoe Production Line Simulation (One-Piece Flow)")
    st.caption(f"Simulation runs for 1 Hour (3600 Seconds). Red = Primary Bottleneck | Orange = Over Takt Time | Blue = Within Takt Time. (v{sim_version})")

    flat_stations = []
    global_station_index = 0

    for idx, row in df.iterrows():
        p_name = row["Nama Proses"]
        mp_count = int(row["Actual MP"])
        std_time = float(row["Standard Time (s)"])
        eff_ct = float(row["Effective CT (s)"])
        is_bn = (p_name == bottleneck_process)
        is_over_takt = bool(eff_ct > takt_time_sec and not is_bn)

        for m in range(mp_count):
            flat_stations.append({
                "station_id": global_station_index,
                "process_name": p_name,
                "display_name": f"{p_name} ({m+1})" if mp_count > 1 else p_name,
                "std_time": std_time,
                "eff_ct": eff_ct,
                "is_bottleneck": is_bn,
                "is_over_takt": is_over_takt
            })
            global_station_index += 1

    stations_json = json.dumps(flat_stations)
    takt_val = float(takt_time_sec)

    html_code = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <style>
            body {{
                font-family: Arial, sans-serif;
                background-color: #e8f5e9;
                margin: 0;
                padding: 4px;
                text-align: center;
            }}
            #canvas-container {{
                background: #ffffff;
                border: 2px solid #a5d6a7;
                border-radius: 8px;
                padding: 10px;
                display: inline-block;
                box-shadow: 0 4px 6px rgba(0,0,0,0.08);
                width: 100%;
                max-width: 1060px;
                box-sizing: border-box;
            }}
            canvas {{
                background: #dcedc8;
                border-radius: 6px;
                width: 100%;
                height: auto;
            }}
            .panel {{
                margin-top: 10px;
                display: flex;
                justify-content: center;
                align-items: center;
                gap: 16px;
                flex-wrap: wrap;
            }}
            .controls {{
                display: flex;
                gap: 10px;
                flex-wrap: wrap;
                justify-content: center;
                align-items: center;
            }}
            .speed-control {{
                display: flex;
                align-items: center;
                gap: 6px;
                font-size: 13px;
                font-weight: bold;
                color: #1e293b;
            }}
            .speed-control input {{
                cursor: pointer;
            }}
            button {{
                background-color: #2563eb;
                color: white;
                border: none;
                padding: 8px 16px;
                font-size: 13px;
                border-radius: 6px;
                cursor: pointer;
                font-weight: bold;
                box-shadow: 0 2px 4px rgba(0,0,0,0.1);
                transition: background-color 0.2s;
            }}
            button:hover {{
                background-color: #1d4ed8;
            }}
            button.reset {{
                background-color: #dc2626;
            }}
            button.reset:hover {{
                background-color: #b91c1c;
            }}
            button.record {{
                background-color: #059669;
            }}
            button.record:hover {{
                background-color: #047857;
            }}
            button.recording-active {{
                background-color: #ea580c;
                animation: pulse 1.2s infinite;
            }}
            @keyframes pulse {{
                0% {{ opacity: 1; }}
                50% {{ opacity: 0.7; }}
                100% {{ opacity: 1; }}
            }}
        </style>
    </head>
    <body>
        <div id="canvas-container">
            <h4 id="timer-display" style="margin: 0 0 6px 0; color: #1e293b; font-size: 14px;">⏱️ Simulation Time: 0.0s / 3600.0s | 🎯 Takt Time: {takt_time_sec:.1f}s/pair</h4>
            <canvas id="simCanvas" width="1040" height="260"></canvas>
            <div class="panel">
                <div class="controls">
                    <button onclick="startSimulation()">▶ Play</button>
                    <button onclick="pauseSimulation()">⏸ Pause</button>
                    <button class="reset" onclick="resetSimulation()">🔄 Reset</button>
                    <div class="speed-control">
                        <span>⚡ Speed: <span id="speed-val">20</span>x</span>
                        <input type="range" id="speedRange" min="1" max="50" value="20" step="1" oninput="updateSpeed(this.value)">
                    </div>
                    <button id="record-btn" class="record" onclick="toggleRecording()">🎥 Record 2m Clip</button>
                </div>
            </div>
        </div>

        <script>
            const SIM_VERSION = {sim_version};
            const stations = {stations_json};
            const taktTime = {takt_val};
            const MAX_TIME = 3600.0;

            const canvas = document.getElementById("simCanvas");
            const ctx = canvas.getContext("2d");
            const timerDisplay = document.getElementById("timer-display");
            const recordBtn = document.getElementById("record-btn");
            const speedValSpan = document.getElementById("speed-val");
            const speedRangeInput = document.getElementById("speedRange");

            if (!window.simState || window.simState.version !== SIM_VERSION) {{
                window.simState = {{
                    version: SIM_VERSION,
                    timeElapsed: 0.0,
                    isRunning: false,
                    isFinished: false,
                    products: [],
                    finishedCount: 0,
                    spawnTimer: 0.0,
                    lastTimestamp: null,
                    speedMultiplier: 20.0
                }};
            }}
            speedRangeInput.value = window.simState.speedMultiplier;
            speedValSpan.innerText = window.simState.speedMultiplier;

            let mediaRecorder = null;
            let recordedChunks = [];
            let isRecording = false;
            let recordTimeout = null;
            let recordCountdownInterval = null;

            const nStations = stations.length;
            const colSpacing = (canvas.width - 30) / Math.max(1, nStations);
            const tableWidth = Math.max(13, Math.min(32, colSpacing * 0.7));
            const tableHeight = Math.max(26, Math.min(42, tableWidth * 1.3));
            const fontSize = Math.max(9, Math.min(12, Math.floor(11 * (10 / Math.max(8, nStations)))));

            function updateSpeed(val) {{
                window.simState.speedMultiplier = parseFloat(val);
                speedValSpan.innerText = val;
            }}

            function getStationCoords(i) {{
                let isTop = (i % 2 === 0);
                let x = 15 + i * colSpacing + (colSpacing / 2);
                let tableY = isTop ? 68 : 192;
                return {{ x: x, tableY: tableY, isTop: isTop }};
            }}

            function drawScene() {{
                ctx.fillStyle = "#dcedc8";
                ctx.fillRect(0, 0, canvas.width, canvas.height);

                // Badge informasi Takt Time di pojok kanan atas canvas
                ctx.fillStyle = "#0f172a";
                ctx.beginPath();
                ctx.roundRect(canvas.width - 178, 8, 168, 22, 5);
                ctx.fill();
                ctx.fillStyle = "#f8fafc";
                ctx.font = "bold 11px Arial";
                ctx.textAlign = "right";
                ctx.fillText("🎯 Takt Time: " + taktTime.toFixed(1) + "s / pair", canvas.width - 18, 23);

                ctx.fillStyle = "#f1f8e9";
                ctx.strokeStyle = "#1f2937";
                ctx.lineWidth = 1.5;
                ctx.fillRect(8, 105, canvas.width - 16, 50);
                ctx.strokeRect(8, 105, canvas.width - 16, 50);

                stations.forEach(function(stn, i) {{
                    let pos = getStationCoords(i);
                    let x = pos.x;
                    let tableY = pos.tableY;
                    let isTop = pos.isTop;

                    let hasShoeAssigned = window.simState.products.some(p =>
                        p.currentStationIdx === i &&
                        (p.status === 'working' || p.status === 'fetching_x' || p.status === 'fetching_y')
                    );

                    let baseColor = "#2563eb";
                    if (stn.is_bottleneck) {{
                        baseColor = "#dc2626";
                    }} else if (stn.is_over_takt) {{
                        baseColor = "#f59e0b";
                    }}

                    ctx.fillStyle = hasShoeAssigned ? baseColor : "#94a3b8";
                    ctx.fillRect(x - tableWidth/2, tableY - tableHeight/2, tableWidth, tableHeight);
                    ctx.strokeStyle = hasShoeAssigned ? "#ffffff" : "#64748b";
                    ctx.lineWidth = 1;
                    ctx.strokeRect(x - tableWidth/2, tableY - tableHeight/2, tableWidth, tableHeight);

                    ctx.textAlign = "center";
                    if (isTop) {{
                        ctx.fillStyle = "#0f172a";
                        ctx.font = "bold " + fontSize + "px Arial";
                        ctx.fillText(stn.display_name, x, tableY - tableHeight/2 - 14);

                        ctx.fillStyle = "#334155";
                        ctx.font = "bold " + (fontSize - 1) + "px Arial";
                        ctx.fillText("CT:" + stn.std_time.toFixed(1) + "s", x, tableY - tableHeight/2 - 4);
                    }} else {{
                        ctx.fillStyle = "#334155";
                        ctx.font = "bold " + (fontSize - 1) + "px Arial";
                        ctx.fillText("CT:" + stn.std_time.toFixed(1) + "s", x, tableY + tableHeight/2 + 10);

                        ctx.fillStyle = "#0f172a";
                        ctx.font = "bold " + fontSize + "px Arial";
                        ctx.fillText(stn.display_name, x, tableY + tableHeight/2 + 21);
                    }}

                    let opX = x - (tableWidth/2 + 6);
                    ctx.fillStyle = hasShoeAssigned ? "#000000" : "#64748b";
                    ctx.beginPath();
                    ctx.arc(opX, tableY, Math.max(3.5, tableWidth/4), 0, Math.PI * 2);
                    ctx.fill();

                    ctx.strokeStyle = hasShoeAssigned ? "#000000" : "#64748b";
                    ctx.lineWidth = 1.2;
                    ctx.beginPath();
                    ctx.arc(opX, tableY, Math.max(6, tableWidth/2.8), Math.PI * 0.72, Math.PI * 1.28);
                    ctx.stroke();

                    if (!hasShoeAssigned) {{
                        let badgeY = isTop ? (tableY - tableHeight/2 - 26) : (tableY + tableHeight/2 + 32);
                        ctx.fillStyle = "#fef3c7";
                        ctx.strokeStyle = "#d97706";
                        ctx.lineWidth = 0.8;
                        ctx.beginPath();
                        ctx.roundRect(x - 24, badgeY - 6, 48, 11, 3);
                        ctx.fill();
                        ctx.stroke();

                        ctx.fillStyle = "#92400e";
                        ctx.font = "bold 8px Arial";
                        ctx.textAlign = "center";
                        ctx.fillText("NO SHOE", x, badgeY + 2);
                    }}

                    let uniqueProcesses = [...new Set(stations.map(s => s.process_name))];
                    let stnProcessName = stn.process_name;
                    let processIndex = uniqueProcesses.indexOf(stnProcessName);

                    let countAtStation = window.simState.products.filter(p => {{
                        if (p.currentStationIdx === i && (p.status === 'working' || p.status === 'fetching_x' || p.status === 'fetching_y')) {{
                            return true;
                        }}
                        if (p.currentProcessStep === processIndex && (p.status === 'conveyor_wait' || p.status === 'conveyor')) {{
                            let candidateStations = stations.map((s, idx) => ({{...s, idx}})).filter(s => s.process_name === stnProcessName);
                            if (candidateStations[0].idx === i) {{
                                return true;
                            }}
                        }}
                        return false;
                    }}).length;

                    if (countAtStation > 0) {{
                        ctx.fillStyle = stn.is_bottleneck ? "#dc2626" : (stn.is_over_takt ? "#d97706" : "#047857");
                        ctx.beginPath();
                        ctx.roundRect(x + (tableWidth/2 + 2), tableY - 9, 24, 12, 2);
                        ctx.fill();
                        ctx.fillStyle = "#ffffff";
                        ctx.font = "bold 9px Arial";
                        ctx.textAlign = "center";
                        ctx.fillText("👟" + countAtStation, x + (tableWidth/2 + 14), tableY - 1);
                    }}
                }});

                window.simState.products.forEach(function(prod) {{
                    let isQueued = (prod.status === 'queued' || prod.status === 'conveyor_wait');
                    ctx.fillStyle = isQueued ? "#fee2e2" : "#ffffff";
                    ctx.strokeStyle = isQueued ? "#dc2626" : "#1f2937";
                    ctx.lineWidth = 1;
                    ctx.beginPath();
                    ctx.roundRect(prod.x - 8, prod.y - 8, 16, 16, 2);
                    ctx.fill();
                    ctx.stroke();

                    ctx.font = "10px Arial";
                    ctx.textAlign = "center";
                    ctx.fillText("👟", prod.x, prod.y + 4);

                    if (prod.status === 'working') {{
                        let stn = stations[prod.currentStationIdx];
                        let pos = getStationCoords(prod.currentStationIdx);
                        let prog = Math.min(100, (prod.workElapsed / stn.std_time) * 100);
                        ctx.fillStyle = "#1e293b";
                        ctx.fillRect(pos.x - 9, pos.tableY + 9, 18, 2.5);
                        ctx.fillStyle = "#10b981";
                        ctx.fillRect(pos.x - 9, pos.tableY + 9, 18 * (prog / 100), 2.5);
                    }}
                }});

                let totalWipInLine = window.simState.products.length;
                ctx.fillStyle = "#111827";
                ctx.font = "bold 11px Arial";
                ctx.textAlign = "left";
                ctx.fillText("⏱️ Time: " + window.simState.timeElapsed.toFixed(0) + "s   |   🎯 Takt: " + taktTime.toFixed(1) + "s   |   📦 Output: " + window.simState.finishedCount + " Pairs   |   🔄 WIP: " + totalWipInLine + " Pairs" + (window.simState.isFinished ? " — ✅ COMPLETED" : ""), 10, 252);

                timerDisplay.innerText = "⏱️ Simulation Time: " + window.simState.timeElapsed.toFixed(1) + "s / 3600.0s | 🎯 Takt Time: " + taktTime.toFixed(1) + "s/pair (Speed: " + window.simState.speedMultiplier + "x)" + (window.simState.isFinished ? " — Completed!" : "");
            }}

            function update(timestamp) {{
                if (!window.simState.isRunning) return;

                if (!window.simState.lastTimestamp) window.simState.lastTimestamp = timestamp;
                let deltaTime = (timestamp - window.simState.lastTimestamp) / 1000;
                window.simState.lastTimestamp = timestamp;

                let adjustedDelta = deltaTime * window.simState.speedMultiplier;
                window.simState.timeElapsed += adjustedDelta;

                if (window.simState.timeElapsed >= MAX_TIME) {{
                    window.simState.timeElapsed = MAX_TIME;
                    window.simState.isRunning = false;
                    window.simState.isFinished = true;
                    drawScene();
                    if (isRecording) stopRecording();
                    return;
                }}

                window.simState.spawnTimer += adjustedDelta;

                if (window.simState.spawnTimer >= Math.max(1.0, taktTime)) {{
                    window.simState.spawnTimer = 0;
                    window.simState.products.push({{
                        id: Math.random(),
                        x: 12,
                        y: 130,
                        status: 'conveyor',
                        currentProcessStep: 0,
                        currentStationIdx: -1,
                        workElapsed: 0
                    }});
                }}

                let uniqueProcesses = [...new Set(stations.map(s => s.process_name))];

                window.simState.products.forEach(function(prod, idx) {{
                    let targetProcName = uniqueProcesses[prod.currentProcessStep];
                    let candidateStations = stations.map((s, i) => Object.assign({{}}, s, {{ idx: i }})).filter(s => s.process_name === targetProcName);

                    let availableStation = candidateStations.find(cs => !window.simState.products.some(p => p.currentStationIdx === cs.idx && (p.status === 'working' || p.status === 'fetching_x' || p.status === 'fetching_y' || p.status === 'returning_y' || p.status === 'returning_x')));

                    if (prod.status === 'conveyor' || prod.status === 'conveyor_wait') {{
                        if (availableStation) {{
                            prod.currentStationIdx = availableStation.idx;
                            let targetPos = getStationCoords(availableStation.idx);

                            prod.targetX = targetPos.x;
                            prod.targetY = targetPos.tableY;
                            prod.status = 'fetching_x';
                        }} else {{
                            let firstStationOfProc = candidateStations[0];
                            let targetPos = getStationCoords(firstStationOfProc.idx);

                            let aheadCount = 0;
                            for (let j = 0; j < idx; j++) {{
                                if (window.simState.products[j].currentProcessStep === prod.currentProcessStep && (window.simState.products[j].status === 'conveyor_wait' || window.simState.products[j].status === 'conveyor')) {{
                                    aheadCount++;
                                }}
                            }}

                            let stopX = targetPos.x - (aheadCount * 22) - 15;
                            if (stopX < 12) stopX = 12;

                            prod.y = 130;
                            if (prod.x < stopX) {{
                                prod.x += 100 * adjustedDelta;
                                if (prod.x >= stopX) {{
                                    prod.x = stopX;
                                    prod.status = 'conveyor_wait';
                                }} else {{
                                    prod.status = 'conveyor';
                                }}
                            }} else {{
                                prod.x = stopX;
                                prod.status = 'conveyor_wait';
                            }}
                        }}
                    }} else if (prod.status === 'fetching_x') {{
                        let moveStep = 200 * adjustedDelta;
                        if (Math.abs(prod.targetX - prod.x) <= moveStep) {{
                            prod.x = prod.targetX;
                            prod.status = 'fetching_y';
                        }} else {{
                            prod.x += (prod.targetX > prod.x) ? moveStep : -moveStep;
                        }}
                        prod.y = 130;
                    }} else if (prod.status === 'fetching_y') {{
                        let moveStep = 200 * adjustedDelta;
                        if (Math.abs(prod.targetY - prod.y) <= moveStep) {{
                            prod.y = prod.targetY;
                            prod.status = 'working';
                            prod.workElapsed = 0;
                        }} else {{
                            prod.y += (prod.targetY > prod.y) ? moveStep : -moveStep;
                        }}
                    }} else if (prod.status === 'working') {{
                        let stn = stations[prod.currentStationIdx];
                        prod.workElapsed += adjustedDelta;

                        if (prod.workElapsed >= stn.std_time) {{
                            prod.currentProcessStep++;
                            if (prod.currentProcessStep >= uniqueProcesses.length) {{
                                window.simState.finishedCount++;
                                prod.status = 'finished';
                            }} else {{
                                prod.status = 'returning_y';
                            }}
                        }}
                    }} else if (prod.status === 'returning_y') {{
                        let moveStep = 200 * adjustedDelta;
                        let targetY = 130;
                        if (Math.abs(targetY - prod.y) <= moveStep) {{
                            prod.y = targetY;
                            prod.status = 'conveyor';
                            prod.workElapsed = 0;
                        }} else {{
                            prod.y += (targetY > prod.y) ? moveStep : -moveStep;
                        }}
                    }}
                }});

                window.simState.products = window.simState.products.filter(p => p.status !== 'finished');

                drawScene();
                window.requestAnimationFrame(update);
            }}

            function startSimulation() {{
                if (!window.simState.isRunning && !window.simState.isFinished) {{
                    window.simState.isRunning = true;
                    window.simState.lastTimestamp = null;
                    window.requestAnimationFrame(update);
                }}
            }}

            function pauseSimulation() {{
                window.simState.isRunning = false;
                window.simState.lastTimestamp = null;
            }}

            function resetSimulation() {{
                if (isRecording) stopRecording();
                pauseSimulation();
                window.simState.timeElapsed = 0;
                window.simState.finishedCount = 0;
                window.simState.spawnTimer = 0;
                window.simState.products = [];
                window.simState.isFinished = false;
                window.simState.lastTimestamp = null;
                drawScene();
            }}

            function toggleRecording() {{
                if (!isRecording) {{
                    startRecording();
                }} else {{
                    stopRecording();
                }}
            }}

            function startRecording() {{
                if (!window.simState.isRunning && !window.simState.isFinished) {{
                    startSimulation();
                }}

                recordedChunks = [];
                const stream = canvas.captureStream(30);

                let options = {{ mimeType: 'video/webm; codecs=vp9' }};
                if (!MediaRecorder.isTypeSupported(options.mimeType)) {{
                    options = {{ mimeType: 'video/webm' }};
                }}

                try {{
                    mediaRecorder = new MediaRecorder(stream, options);
                }} catch (e) {{
                    mediaRecorder = new MediaRecorder(stream);
                }}

                mediaRecorder.ondataavailable = function(event) {{
                    if (event.data.size > 0) {{
                        recordedChunks.push(event.data);
                    }}
                }};

                mediaRecorder.onstop = function() {{
                    const blob = new Blob(recordedChunks, {{ type: 'video/webm' }});
                    const url = URL.createObjectURL(blob);
                    const a = document.createElement('a');
                    a.style.display = 'none';
                    a.href = url;
                    a.download = 'line_balancing_simulation_clip.webm';
                    document.body.appendChild(a);
                    a.click();
                    setTimeout(() => {{
                        document.body.removeChild(a);
                        window.URL.revokeObjectURL(url);
                    }}, 100);
                }};

                mediaRecorder.start();
                isRecording = true;
                recordBtn.classList.add("recording-active");

                let secondsLeft = 120;
                recordBtn.innerText = "⏹ Stop Rec (" + Math.floor(secondsLeft/60) + "m " + (secondsLeft%60) + "s)";

                recordCountdownInterval = setInterval(() => {{
                    secondsLeft--;
                    if (secondsLeft > 0) {{
                        let m = Math.floor(secondsLeft / 60);
                        let s = secondsLeft % 60;
                        recordBtn.innerText = "⏹ Stop Rec (" + m + "m " + s + "s)";
                    }}
                }}, 1000);

                recordTimeout = setTimeout(() => {{
                    if (isRecording) stopRecording();
                }}, 120000);
            }}

            function stopRecording() {{
                if (mediaRecorder && mediaRecorder.state !== 'inactive') {{
                    mediaRecorder.stop();
                }}
                isRecording = false;
                clearTimeout(recordTimeout);
                clearInterval(recordCountdownInterval);
                recordBtn.classList.remove("recording-active");
                recordBtn.innerText = "🎥 Record 2m Clip";
            }}

            drawScene();
            if (window.simState.isRunning) {{
                window.requestAnimationFrame(update);
            }}
        </script>
    </body>
    </html>
    """

    st.components.v1.html(html_code, height=415, scrolling=False)

    # --- STEP 3: YAMAZUMI CHART ---
    st.markdown("---")
    st.subheader("3. Yamazumi Chart (Effective CT vs Takt Time Analysis)")

    over_takt_processes = df[df["Effective CT (s)"] > takt_time_sec]["Nama Proses"].tolist()
    secondary_over_takt = [p for p in over_takt_processes if p != bottleneck_process]

    fig_bar = go.Figure()
    colors = []
    for i, row_item in df.iterrows():
        if i == bottleneck_idx:
            colors.append("#EF4444")
        elif row_item["Effective CT (s)"] > takt_time_sec:
            colors.append("#F59E0B")
        else:
            colors.append("#3B82F6")

    fig_bar.add_trace(go.Bar(
        x=df["Nama Proses"],
        y=df["Effective CT (s)"],
        text=[f"{ct:.1f}s (MP:{mp})" for ct, mp in zip(df["Effective CT (s)"], df["Actual MP"])],
        textposition="auto",
        marker_color=colors
    ))

    fig_bar.add_hline(
        y=takt_time_sec,
        line_dash="dash",
        line_color="red",
        annotation_text=f"Target Takt Time ({takt_time_sec:.1f}s)"
    )

    fig_bar.update_layout(height=380, template="plotly_white")
    st.plotly_chart(fig_bar, use_container_width=True, key=f"yamazumi_chart_{sim_version}")

    if secondary_over_takt:
        st.warning(
            f"⚠️ **Over Takt Time (> {takt_time_sec:.1f}s)**: **{', '.join(secondary_over_takt)}** "
            f"juga melebihi Takt Time sehingga aliran/antrean di line dapat tertahan sebelum mencapai bottleneck utama (**{bottleneck_process}**)."
        )

    # --- STEP 4: INDUSTRIAL ENGINEERING (IE) EXECUTIVE SUMMARY ---
    st.markdown("---")
    st.subheader("📋 4. Industrial Engineering (IE) Executive Summary")

    over_takt_note = (
        f" Additionally, **{', '.join(secondary_over_takt)}** also exceeds Takt Time (`{takt_time_sec:.2f}s`), which can create upstream congestion/queuing and mask the true flow impact of the primary bottleneck."
        if secondary_over_takt
        else ""
    )

    st.markdown(f"""
    * **Bottleneck Identification & Action**: Process **`{bottleneck_process}`** acts as the primary constraint with an Effective CT of **`{max_ct:.2f}s`** (vs Takt Time **`{takt_time_sec:.2f}s`**).{over_takt_note} Prioritize **method engineering**, **work balancing**, or **operator upskilling** before adding extra manpower.
    * **Key Performance Indicators (KPIs & Cost)**:
      * **Manpower Utilization**: **`{mp_utilization:.1f}%`** *(Recommended standard: **$\ge$ 85%**).* If below target, optimize work allocation rather than adding workers.
      * **Line Efficiency**: **`{line_efficiency:.1f}%`** *(Cycle time balance across stations).*
      * **Labor Productivity**: **`{labor_productivity:.1f} Pairs/Person/Hour`**.
      * **Labor Cost per Pair**: **`${labor_cost_per_pair_usd:,.2f} USD`** *(Calculated from monthly salary of Rp{monthly_salary_idr:,.0f}, FX rate of Rp{fx_rate:,.0f}, standard divider of **173 hours/month**, total manpower of `{total_actual_mp}`, and target production rate).*
    """)
