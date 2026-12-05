/* RepairLens UI — Talks to /api/* (Local Snapdragon NPU or Cloud Vercel Serverless). */
"use strict";

const $ = (id) => document.getElementById(id);
const BYOK_KEY_STORAGE = "repairlens_byok_key";
const BYOK_PROV_STORAGE = "repairlens_byok_provider";

const state = {
  session: null,
  status: null,
  stream: null,
  mediaRecorder: null,
  chunks: [],
  recording: false,
  selectedDeviceId: "smartphone",
};

// ---------- helpers -------------------------------------------------------
async function api(path, opts = {}) {
  const headers = opts.body instanceof FormData
    ? { ...(opts.headers || {}) }
    : { "Content-Type": "application/json", ...(opts.headers || {}) };
  const res = await fetch(path, { ...opts, headers });
  if (!res.ok) {
    let detail = res.statusText;
    try { detail = (await res.json()).detail || detail; } catch (_) { /* ignore */ }
    throw new Error(detail);
  }
  return res.json();
}

function show(el, on) { if (el) el.classList.toggle("hidden", !on); }

function getByokConfig() {
  return {
    api_key: localStorage.getItem(BYOK_KEY_STORAGE) || "",
    ai_provider: localStorage.getItem(BYOK_PROV_STORAGE) || "gemini",
  };
}

function syncByokUI() {
  const { api_key, ai_provider } = getByokConfig();
  if ($("byok-provider")) $("byok-provider").value = ai_provider;
  if ($("byok-key")) $("byok-key").value = api_key;
  if ($("byok-status")) {
    $("byok-status").textContent = api_key
      ? `Mode: BYOK (${ai_provider.toUpperCase()}) + Simulated NPU`
      : "Mode: Simulated NPU + Template Reasoner";
  }
}

// ---------- status --------------------------------------------------------
async function refreshStatus() {
  try {
    const st = await api("/api/status");
    state.status = st;
    const net = $("badge-net");
    net.textContent = st.vercel_serverless ? "CLOUD SERVERLESS" : (st.offline ? "OFFLINE MODE" : "ONLINE — LOCAL");
    net.className = "badge badge-net " + (st.offline ? "off" : "ok");

    const hw = st.hardware;
    $("badge-ep").textContent = `EP: ${hw.active_provider.replace("ExecutionProvider", "")}` +
      (hw.npu_present ? " · NPU" : "");
    $("badge-ep").className = "badge badge-ep " + (hw.qnn_available ? "ok" : "");

    const npuBadge = $("badge-npu");
    if (npuBadge && st.npu) {
      npuBadge.textContent = `NPU: ${st.npu.active_provider.split("[")[0]}`;
      npuBadge.className = "badge badge-npu " + (st.npu.accelerated ? "ok" : "");
    }

    const llm = $("badge-llm");
    const byok = getByokConfig();
    llm.textContent = byok.api_key ? `LLM: BYOK (${byok.ai_provider})` : `LLM: ${st.models.llm.mode}`;
    llm.className = "badge badge-llm " + (st.models.llm.available || byok.api_key ? "ok" : "off");

    const asr = $("badge-asr");
    asr.textContent = `ASR: ${st.models.asr.name}` + (st.models.asr.ready ? " ✓" : "");
    asr.className = "badge badge-asr " + (st.models.asr.error ? "err" : "ok");

    const rows = [
      ["CPU", hw.cpu],
      ["Architecture", hw.arch],
      ["OS", hw.os],
      ["Snapdragon", hw.is_snapdragon ? "YES" : "Simulated (Cloud/Dev)"],
      ["NPU device", hw.npu_present ? "present" : "Simulated Hexagon HTP"],
      ["Active provider", hw.active_provider],
      ["NPU Engine", st.npu ? `${st.npu.soc} (${st.npu.power_profile})` : "Ready"],
      ["Knowledge", st.knowledge_devices.length + " devices"],
      ["Mode", st.mode],
    ];
    document.querySelector("#sys-table tbody").innerHTML =
      rows.map(([k, v]) => `<tr><td>${k}</td><td>${v}</td></tr>`).join("");

    if (hw.notes && hw.notes.length) {
      document.querySelector("#sys-table tbody").innerHTML +=
        hw.notes.map((n) => `<tr><td>note</td><td>${n}</td></tr>`).join("");
    }
  } catch (e) {
    $("badge-net").textContent = "SERVER DOWN";
    $("badge-net").className = "badge err";
  }
}

async function refreshBench() {
  try {
    const b = await api("/api/benchmarks");
    if (!b.available) { $("bench-box").textContent = b.note; return; }
    const d = b.data;
    const lines = [`hw: ${d.hardware || "?"}`, `runs: ${d.runs ?? "?"}`];
    for (const r of (d.results || [])) {
      lines.push(`${r.name}: p50=${r.p50_ms}ms p95=${r.p95_ms}ms ep=${r.ep}`);
    }
    $("bench-box").textContent = lines.join("\n");
  } catch (_) {
    $("bench-box").textContent = "NOT EXECUTED";
  }
}

// ---------- BYOK AI Config ------------------------------------------------
$("btn-save-byok")?.addEventListener("click", () => {
  const key = ($("byok-key")?.value || "").trim();
  const prov = $("byok-provider")?.value || "gemini";
  if (key) {
    localStorage.setItem(BYOK_KEY_STORAGE, key);
  } else {
    localStorage.removeItem(BYOK_KEY_STORAGE);
  }
  localStorage.setItem(BYOK_PROV_STORAGE, prov);
  syncByokUI();
  refreshStatus();
});

$("btn-clear-byok")?.addEventListener("click", () => {
  localStorage.removeItem(BYOK_KEY_STORAGE);
  syncByokUI();
  refreshStatus();
});

// ---------- camera & synthetic test frames --------------------------------
$("btn-cam").addEventListener("click", async () => {
  if (state.stream) {
    state.stream.getTracks().forEach((t) => t.stop());
    state.stream = null;
    $("video").style.display = "none";
    $("video-placeholder").style.display = "flex";
    $("btn-cam").textContent = "Start camera";
    $("btn-shot").disabled = true;
    return;
  }
  try {
    state.stream = await navigator.mediaDevices.getUserMedia(
      { video: { width: { ideal: 1280 }, height: { ideal: 960 } }, audio: false });
    $("video").srcObject = state.stream;
    $("video").style.display = "block";
    $("video-placeholder").style.display = "none";
    $("btn-cam").textContent = "Stop camera";
    $("btn-shot").disabled = false;
  } catch (e) {
    $("video-placeholder").textContent = "Camera unavailable: " + e.message;
  }
});

function captureFrame() {
  const video = $("video");
  const canvas = document.createElement("canvas");
  canvas.width = video.videoWidth || 640;
  canvas.height = video.videoHeight || 480;
  canvas.getContext("2d").drawImage(video, 0, 0);
  return new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.92));
}

function makeSyntheticLedBlob() {
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 192;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#0b0f17";
  ctx.fillRect(0, 0, 256, 192);
  // Amber LED glow in center
  const grad = ctx.createRadialGradient(128, 96, 4, 128, 96, 42);
  grad.addColorStop(0, "#ffb703");
  grad.addColorStop(0.5, "#fb8500");
  grad.addColorStop(1, "rgba(0,0,0,0)");
  ctx.fillStyle = grad;
  ctx.beginPath();
  ctx.arc(128, 96, 42, 0, Math.PI * 2);
  ctx.fill();
  return new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.92));
}

function makeSyntheticCrackBlob() {
  const canvas = document.createElement("canvas");
  canvas.width = 320;
  canvas.height = 320;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#161b22";
  ctx.fillRect(0, 0, 320, 320);
  ctx.strokeStyle = "#f8fafc";
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  ctx.moveTo(40, 45);
  ctx.lineTo(155, 160);
  ctx.lineTo(275, 250);
  ctx.moveTo(155, 160);
  ctx.lineTo(255, 65);
  ctx.moveTo(155, 160);
  ctx.lineTo(65, 270);
  ctx.stroke();
  return new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.92));
}

async function submitObservationBlob(blob) {
  if (!blob) return;
  const fd = new FormData();
  fd.append("file", blob, "frame.jpg");
  const devId = state.session?.device?.id || state.selectedDeviceId || "router";
  try {
    const out = await api(`/api/observe?device_id=${encodeURIComponent(devId)}`, { method: "POST", body: fd });
    renderSession(out);
    if (out.vision) {
      const v = out.vision;
      $("vision-out").textContent =
        `LED: ${v.color} · state=${v.state} · conf=${Math.round(v.confidence * 100)}% · ${v.note}`;
      show($("vision-out"), true);
    }
  } catch (e) {
    $("status-msg").textContent = "I can't reliably see the device. Please adjust the camera. (" + e.message + ")";
  }
}

async function observeOnce() {
  const blob = await captureFrame();
  await submitObservationBlob(blob);
}

$("btn-shot").addEventListener("click", observeOnce);
$("btn-reobserve").addEventListener("click", observeOnce);
$("btn-sim-led")?.addEventListener("click", async () => {
  const blob = await makeSyntheticLedBlob();
  await submitObservationBlob(blob);
});

// ---------- microphone ------------------------------------------------------
async function toggleMic() {
  if (state.stream && state.stream.getAudioTracks().length) {
    stopMic();
    return;
  }
  try {
    const micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
    if (state.stream) {
      state.stream.addTrack(micStream.getAudioTracks()[0]);
    } else {
      state.stream = micStream;
    }
    $("mic-state").textContent = "Microphone ready";
    $("btn-mic").textContent = "Stop microphone";
    $("btn-record").disabled = false;
  } catch (e) {
    $("mic-state").textContent = "Microphone unavailable: " + e.message;
  }
}

function stopMic() {
  if (state.mediaRecorder && state.recording) state.mediaRecorder.stop();
  if (state.stream) {
    state.stream.getAudioTracks().forEach((t) => t.stop());
    if (!state.stream.getVideoTracks().length) {
      state.stream = null;
      $("video").style.display = "none";
      $("video-placeholder").style.display = "flex";
      $("btn-cam").textContent = "Start camera";
      $("btn-shot").disabled = true;
    }
  }
  $("mic-state").textContent = "Microphone idle";
  $("btn-mic").textContent = "Start microphone";
  $("btn-record").disabled = true;
}

$("btn-mic").addEventListener("click", toggleMic);

$("btn-record").addEventListener("click", () => {
  if (state.recording && state.mediaRecorder) {
    state.mediaRecorder.stop();
    return;
  }
  const audioOnly = new MediaStream(state.stream.getAudioTracks());
  const mime = MediaRecorder.isTypeSupported("audio/webm") ? "audio/webm" : "";
  state.mediaRecorder = new MediaRecorder(audioOnly, mime ? { mimeType: mime } : undefined);
  state.chunks = [];
  state.mediaRecorder.ondataavailable = (e) => { if (e.data.size) state.chunks.push(e.data); };
  state.mediaRecorder.onstop = async () => {
    state.recording = false;
    $("btn-record").textContent = "Record symptom";
    $("mic-state").textContent = "Transcribing locally…";
    const blob = new Blob(state.chunks, { type: "audio/webm" });
    const fd = new FormData();
    fd.append("file", blob, "symptom.webm");
    try {
      const out = await fetch("/api/transcribe", { method: "POST", body: fd }).then(async (r) => {
        if (!r.ok) {
          const j = await r.json();
          throw new Error(j.user_message || j.detail || "transcription failed");
        }
        return r.json();
      });
      $("symptom-text").value = out.text;
      $("mic-state").textContent =
        `Transcribed in ${out.latency_ms} ms (local ${out.model})`;
      await submitSymptom(out.text);
    } catch (e) {
      $("mic-state").textContent = e.message;
    }
  };
  state.mediaRecorder.start();
  state.recording = true;
  $("btn-record").textContent = "Stop recording";
  $("mic-state").textContent = "Recording… speak the problem";
});

// ---------- session actions --------------------------------------------------
async function submitSymptom(text) {
  const t = (text ?? $("symptom-text").value).trim();
  if (!t) { $("status-msg").textContent = "Please describe the problem you are seeing."; return; }
  const { api_key, ai_provider } = getByokConfig();
  const deviceId = state.session?.device?.id || state.selectedDeviceId || "smartphone";
  try {
    renderSession(await api("/api/session/symptom", {
      method: "POST",
      body: JSON.stringify({ text: t, device_id: deviceId, api_key, ai_provider }),
    }));
  } catch (e) {
    $("status-msg").textContent = e.message;
  }
}
$("btn-send-symptom").addEventListener("click", () => submitSymptom());

$("btn-done").addEventListener("click", async () => {
  const deviceId = state.session?.device?.id || state.selectedDeviceId || "smartphone";
  try {
    renderSession(await api("/api/session/action_done", {
      method: "POST",
      body: JSON.stringify({ device_id: deviceId }),
    }));
  } catch (e) { $("status-msg").textContent = e.message; }
});

$("btn-reset").addEventListener("click", async () => {
  try {
    renderSession(await api("/api/session/reset", { method: "POST", body: "{}" }));
    show($("vision-out"), false);
  } catch (e) { $("status-msg").textContent = e.message; }
});

// ---------- Visual Damage Inspection -----------------------------------------
async function runDamageInspection(fileOrBlob, filename = "frame.jpg") {
  $("damage-summary").textContent = "Analyzing frame via Snapdragon NPU...";
  show($("damage-result-box"), true);
  const fd = new FormData();
  fd.append("file", fileOrBlob, filename);
  try {
    const res = await fetch("/api/diagnostics/vision/damage", { method: "POST", body: fd }).then(r => r.json());
    $("damage-summary").textContent = `${res.summary} (Severity: ${res.overall_severity}, NPU Latency: ${res.telemetry?.latency_ms?.toFixed(1) || "?"}ms)`;
    if (res.findings && res.findings.length) {
      $("damage-findings-list").innerHTML = res.findings.map(f =>
        `<li><b>${f.damage_type}</b> (${Math.round(f.confidence * 100)}%) on <i>${f.affected_component}</i> — ${f.suggested_repair_action}</li>`
      ).join("");
    } else {
      $("damage-findings-list").innerHTML = "<li>No cracks, dents, or optical abrasions detected.</li>";
    }
    window.repairLensHud3D?.updateTelemetry({ damageSeverity: res.overall_severity, npuBurst: true });
    window.repairLensHud3D?.selectSubsystem("display");
  } catch (err) {
    $("damage-summary").textContent = `Damage analysis error: ${err.message}`;
  }
}

$("btn-upload-damage").addEventListener("click", () => {
  $("damage-file-input").click();
});

$("damage-file-input").addEventListener("change", async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  await runDamageInspection(file, file.name);
});

$("btn-sim-crack")?.addEventListener("click", async () => {
  const blob = await makeSyntheticCrackBlob();
  await runDamageInspection(blob, "synthetic_crack.jpg");
});

// ---------- Hardware Diagnostics ---------------------------------------------
$("btn-run-hw").addEventListener("click", async () => {
  $("hw-score-badge").textContent = "Executing hardware telemetry probe...";
  show($("hw-result-box"), true);
  try {
    const res = await api("/api/diagnostics/hardware/run", { method: "POST" });
    $("hw-score-badge").textContent = `Overall Hardware Health: ${res.overall_score}/100`;
    $("hw-details").innerHTML = `
      <div>🔋 <b>Battery:</b> ${res.battery.health_state} (${res.battery.state_of_health_pct}% SoH, Swelling: ${res.battery.swelling_risk})</div>
      <div>🖥 <b>Display:</b> ${res.display.verdict} (Score: ${res.display.score}/100, Defect Count: ${res.display.defect_count})</div>
      <div>📱 <b>Touch:</b> ${res.touch.verdict} (${res.touch.coverage_pct}% coverage, Jitter: ${res.touch.jitter_ms}ms)</div>
      <div>🌡 <b>Thermals:</b> ${res.thermal.throttling_state} (Max: ${res.thermal.max_temperature_c}°C, Cooling Eff: ${res.thermal.cooling_efficiency_pct}%)</div>
      <div style="margin-top: 4px; color: #94a3b8;">${res.summary}</div>
    `;
    window.repairLensHud3D?.updateTelemetry({
      batteryPct: res.battery.state_of_health_pct,
      maxTempC: res.thermal.max_temperature_c,
      npuBurst: true,
    });
    window.repairLensHud3D?.selectSubsystem("battery");
  } catch (err) {
    $("hw-score-badge").textContent = `Diagnostics error: ${err.message}`;
  }
});

// ---------- Cost Estimation & Decision Matrix --------------------------------
$("btn-estimate-cost").addEventListener("click", async () => {
  const currency = $("currency-select").value || "USD";
  const deviceId = state.session?.device?.id || state.selectedDeviceId || "smartphone";
  try {
    const res = await api("/api/diagnostics/cost/estimate", {
      method: "POST",
      body: JSON.stringify({ device_id: deviceId, currency })
    });
    show($("cost-result-box"), true);
    $("decision-badge").textContent = `Decision: ${res.decision.decision} (Repairability: ${res.decision.repairability_score}/10)`;
    $("cost-breakdown").innerHTML = `
      <div><b>Total Estimated Cost:</b> <span style="font-size: 16px; color: #34d399; font-weight: bold;">${res.formatted_total}</span></div>
      <div>Parts Subtotal: $${res.parts_subtotal_usd.toFixed(2)} (${res.parts.length} part(s))</div>
      <div>Labor: $${res.labor.total_labor_usd.toFixed(2)} (${res.labor.tier}, ${res.labor.estimated_hours} hrs)</div>
      <div>Carbon Avoided: ~${res.decision.carbon_avoided_kg_co2e} kg CO₂e</div>
      <div style="margin-top: 4px; color: #94a3b8;">${res.decision.rationale}</div>
    `;
  } catch (err) {
    $("decision-badge").textContent = `Cost estimate error: ${err.message}`;
  }
});

// ---------- Audit Report Exporter --------------------------------------------
$("btn-gen-audit").addEventListener("click", async () => {
  const deviceId = state.session?.device?.id || state.selectedDeviceId || "smartphone";
  $("status-msg").textContent = "Generating cryptographic diagnostic audit certification...";
  try {
    const res = await api("/api/diagnostics/audit/generate", {
      method: "POST",
      body: JSON.stringify({ device_id: deviceId })
    });
    const id = res.report_id;
    const qs = `?device_id=${encodeURIComponent(deviceId)}`;
    $("link-audit-json").href = `/api/diagnostics/audit/${id}/json${qs}`;
    $("link-audit-html").href = `/api/diagnostics/audit/${id}/html${qs}`;
    $("link-audit-pdf").href = `/api/diagnostics/audit/${id}/pdf${qs}`;
    show($("audit-download-row"), true);
    $("status-msg").textContent = `Audit Report ${id} generated! Certified with SHA-256 fingerprint.`;
  } catch (err) {
    $("status-msg").textContent = `Report generation failed: ${err.message}`;
  }
});

// ---------- Snapdragon NPU Benchmark -----------------------------------------
$("btn-bench-npu").addEventListener("click", async () => {
  $("npu-telemetry-box").textContent = "Running Snapdragon Hexagon HTP forward pass iterations...";
  try {
    const res = await api("/api/diagnostics/npu/benchmark", {
      method: "POST",
      body: JSON.stringify({ runs: 10 })
    });
    $("npu-telemetry-box").innerHTML = `
      <div><b>Provider:</b> ${res.provider}</div>
      <div><b>Precision:</b> ${res.precision} | <b>Latency (p50):</b> ${res.p50_ms} ms (p95: ${res.p95_ms} ms)</div>
      <div><b>Throughput:</b> ${res.tops} TOPS | <b>Power:</b> ${res.power_mw} mW</div>
    `;
    window.repairLensHud3D?.updateTelemetry({ npuBurst: true });
    window.repairLensHud3D?.selectSubsystem("npu");
  } catch (err) {
    $("npu-telemetry-box").textContent = `NPU benchmark error: ${err.message}`;
  }
});

// ---------- devices -----------------------------------------------------------
async function loadDevices() {
  const d = await api("/api/devices");
  $("device-buttons").innerHTML = d.devices.map((dev) =>
    `<button class="btn" data-id="${dev.id}">${dev.name}</button>`).join("");
  $("device-buttons").querySelectorAll("button").forEach((b) => {
    b.addEventListener("click", async () => {
      state.selectedDeviceId = b.dataset.id;
      window.repairLensHud3D?.setDeviceProfile(b.dataset.id);
      try {
        renderSession(await api("/api/session/device", {
          method: "POST", body: JSON.stringify({ device_id: b.dataset.id }),
        }));
      } catch (e) { $("status-msg").textContent = e.message; }
    });
  });
}

// ---------- init ---------------------------------------------------------------
(async function init() {
  syncByokUI();
  try { renderSession(await api("/api/session")); } catch (_) { /* server down */ }
  await loadDevices();
  await refreshStatus();
  await refreshBench();
  setInterval(refreshStatus, 30000);
})();

const TERMINAL = new Set(["RESOLVED", "STOPPED_UNSAFE", "ESCALATE_SERVICE"]);

function renderSession(s) {
  state.session = s;
  if (s.device?.id) {
    state.selectedDeviceId = s.device.id;
    window.repairLensHud3D?.setDeviceProfile(s.device.id);
  }
  const pill = $("state-pill");
  pill.textContent = s.state;
  pill.className = "state-pill" +
    (s.state === "STOPPED_UNSAFE" || s.state === "ESCALATE_SERVICE" ? " danger" :
     s.state === "RESOLVED" ? " ok" : "");
  $("progress-fill").style.width =
    `${Math.round(100 * s.progress.step / Math.max(1, s.progress.total))}%`;
  const stageIdx = Math.min(5, Math.floor(6 * s.progress.step / Math.max(1, s.progress.total)));
  document.querySelectorAll(".stage").forEach((el) => {
    const i = Number(el.dataset.stage);
    el.classList.toggle("active", i === stageIdx && !TERMINAL.has(s.state));
    el.classList.toggle("done", i < stageIdx || TERMINAL.has(s.state));
  });
  $("status-msg").textContent = s.status_message;

  const hasEv = s.observations.length > 0;
  show($("evidence-block"), hasEv);
  if (hasEv) {
    $("evidence-list").innerHTML = s.observations.map((o) =>
      `<li>[${o.phase}] ${o.indicator} = <b>${o.value}</b> ` +
      `(${Math.round(o.confidence * 100)}%) — OBSERVED</li>`).join("");
  }

  const hasDiag = s.hypotheses.length > 0 && s.explanation;
  show($("diagnosis-block"), hasDiag);
  if (hasDiag) {
    const srcLabel = s.explanation_source === "llm"
      ? "  [local LLM]"
      : s.explanation_source.startsWith("byok-")
        ? `  [${s.explanation_source.toUpperCase()}]`
        : "  [template / Simulated NPU]";
    $("explanation").textContent = s.explanation + srcLabel;
    $("hyp-list").innerHTML = s.hypotheses.map((h) =>
      `<li>${h.title} — ${Math.round(h.confidence * 100)}%</li>`).join("");
    $("conf-fill").style.width = `${Math.round(s.confidence * 100)}%`;
    $("conf-val").textContent = `${Math.round(s.confidence * 100)}%`;
  }

  const hasAction = !!s.current_action && s.state === "ACTION_RECOMMENDED";
  show($("action-block"), hasAction);
  if (s.current_action) {
    $("action-text").textContent = s.current_action.text;
    $("action-verify").textContent = s.current_action.verification_note
      ? `Verify: ${s.current_action.verification_note}` : "";
  }
  show($("verify-block"), s.state === "ACTION_PERFORMED");
  if (s.state === "ACTION_PERFORMED") {
    $("verify-msg").textContent = s.status_message;
  }

  const unsafe = s.state === "STOPPED_UNSAFE" || s.state === "ESCALATE_SERVICE";
  show($("safety-block"), unsafe);
  if (unsafe) {
    $("safety-list").innerHTML =
      (s.safety_block_reasons.length ? s.safety_block_reasons : [s.status_message])
        .map((r) => `<li>${r}</li>`).join("");
  }

  $("event-log").innerHTML = [...s.events].reverse().slice(0, 14).map((e) =>
    `<li>${e.at} — ${e.event} → ${e.state}${e.detail ? " (" + e.detail + ")" : ""}</li>`
  ).join("");

  $("btn-done").disabled = !(s.state === "ACTION_RECOMMENDED");
}
