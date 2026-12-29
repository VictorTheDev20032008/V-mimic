/* Parcel Sorting: giao diện của /api/parcel/*. Mọi chữ từ LLM hoặc người dùng đều vào DOM bằng textContent. */
"use strict";

const API = "/api/parcel";
const $ = (id) => document.getElementById(id);
const EXAMPLES = ["Đưa K3 qua khay B trước, rồi chuyển sang khay A", "Cho ly thủy tinh vào khay A nhẹ tay", "Phân loại tất cả", "Đưa K5 đi"];
const TIERS = ["Giọng nói", "Chữ", "Bộ não", "Physics Envelope", "Panda", "Physics Gate", "Vault"];
const MODES = {
  LIVE_GEMINI: ["Gemini", "pill-emerald"], LOCAL_LLM: ["LLM cục bộ", "pill-blue"], LIVE_VNPT: ["VNPT", "pill-emerald"],
  LOCAL_HEURISTIC: ["Bộ luật offline", "pill-fps"], VAULT_RECALL: ["Gọi lại từ Vault", "pill-blue"], SCRIPTED: ["Kịch bản", "pill-fps"],
};
const VAULT_LABEL = { VERIFIED: ["Verified", "ok-t"], EXPERIMENTAL: ["Experimental", "warn-t"], REJECTED: ["Quarantine", "bad-t"], DEPRECATED: ["Ngừng dùng", "muted"] };
const VAULT_REASON = {
  awaiting_validation: "Chưa kiểm chứng", passed_validation: "Đã đạt kiểm chứng", safety_violation_in_validation: "Có lượt vi phạm an toàn",
  invalid_physics_in_validation: "Có lượt vật lý không hợp lệ", pass_rate_below_threshold: "Tỉ lệ đạt dưới ngưỡng", physics_config_changed: "Hết hạn vì cấu hình vật lý đã đổi",
  episode_completed: "Có chặng không đạt", episode_claim_rejected: "Bộ não khai xong nhưng vật lý không xác nhận", episode_aborted: "Bộ não bỏ dở", episode_estopped: "Bị E-Stop",
  episode_turn_limit: "Hết số lượt cho phép", episode_error: "Lỗi khi chạy",
};

const VAULT_PROBLEM = {
  bundle_digest_mismatch: "nội dung đã bị sửa sau khi lưu", physics_config_changed: "cấu hình vật lý đã đổi từ lúc lưu", validation_record_mismatch: "hồ sơ kiểm chứng không khớp",
};

let catalog = null, state = null, seen = 0, question = null, steps = [], places = {}, lastAudit = null, listening = false;
const tier = TIERS.map(() => ["", ""]);

// --- tiện ích -----------------------------------------------------------------

function el(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined && text !== null) n.textContent = text;
  return n;
}

let toastTimer = 0;
function toast(msg) {
  $("toast").textContent = msg;
  $("toast").classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => $("toast").classList.add("hidden"), 5200);
}

async function call(path, body, method) {
  const res = await fetch(API + path, body === undefined && !method ? {} : {
    method: method || "POST", headers: { "Content-Type": "application/json" }, body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : `Máy chủ trả mã ${res.status}`);
  return data;
}

const act = (fn) => async (...a) => { try { await fn(...a); } catch (e) { toast(e.message); } finally { poll(); } };
const place = (id) => places[id] || id;
const force = (v) => (v === null || v === undefined ? "–" : `${v.toFixed(1)} N`);

function setTier(i, cls, note) {
  tier[i] = [cls, note ?? tier[i][1]];
  const n = $("tiers").children[i];
  n.className = `tier ${cls}`;
  n.lastChild.textContent = tier[i][1];
}

// --- lệnh và giọng nói -----------------------------------------------------------

// Bản sao của is_emergency_stop() trong agent_loop.py, để cắt ngay từ kết quả nghe tạm; máy chủ vẫn kiểm tra lại.
const STOP_ANYWHERE = /dừng khẩn|dừng ngay|dừng lại ngay|ngừng ngay|e[\s-]?stop|emergency stop|dung khan/;
const STOP_FIRST = /^(?:robot |ơi |này |hãy |ê )*(?:dừng|ngừng|stop|dung lai|dung ngay|ngung lai|dung$)(?![\p{L}\p{N}_])/u;
function isStop(text) {
  const t = text.toLowerCase().normalize("NFC").replace(/[!.,?…]+/g, " ").replace(/\s+/g, " ").trim();
  return STOP_ANYWHERE.test(t) || STOP_FIRST.test(t);
}

async function submit(text, source = "text", confidence = null) {
  text = text.normalize("NFC").trim();
  if (!text) return;
  if (isStop(text)) { $("text").value = ""; return call("/command", { text, source }); }
  if (state?.running) return toast("Robot đang chạy. Lúc này chỉ nhận lệnh dừng.");
  $("text").value = "";
  setTier(0, "ok", source === "text" ? "gõ phím" : "đã nghe");
  setTier(1, "ok", { text: "nhập tay", web_speech: "Web Speech", vnpt_smartvoice: "VNPT SmartVoice" }[source]);
  if (question) await call("/clarify", { answer_vi: text });
  else await call("/command", { text, source, confidence, dry_run: $("dry").checked, session_revision: state?.session_revision ?? null });
}

const estop = () => call("/disturb", { kind: "e_stop" });

const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
let recogniser = null, recorder = null, stopSentFor = -1; // số thứ tự đoạn nói đã gửi lệnh dừng, để kết quả tạm không gửi lặp

function setListening(on) {
  listening = on;
  $("mic").setAttribute("aria-pressed", String(on));
  if (on) setTier(0, "active", "đang nghe"); else if (tier[0][0] === "active") setTier(0, "", "");
}

function startWebSpeech() {
  recogniser = new Speech();
  recogniser.lang = "vi-VN";
  recogniser.interimResults = true;
  recogniser.continuous = true;
  recogniser.onstart = () => { stopSentFor = -1; };
  recogniser.onresult = (ev) => {
    let interim = "";
    for (let i = ev.resultIndex; i < ev.results.length; i++) {
      const r = ev.results[i], said = r[0].transcript;
      if (isStop(said)) {
        if (stopSentFor !== i) { stopSentFor = i; act(submit)(said, "web_speech"); }
        $("text").value = "";
        continue;
      }
      if (r.isFinal) act(submit)(said, "web_speech", r[0].confidence || null); else interim += said;
    }
    if (interim) $("text").value = interim;
  };
  recogniser.onerror = (ev) => {
    if (ev.error === "no-speech" || ev.error === "aborted") return;
    toast({ "not-allowed": "Trình duyệt chưa cho phép dùng micro. Bạn vẫn có thể gõ lệnh.", network: "Dịch vụ nghe của trình duyệt không kết nối được. Hãy gõ lệnh." }[ev.error] || `Không nghe được (${ev.error}). Hãy gõ lệnh.`);
    setListening(false);
  };
  recogniser.onend = () => { if (listening) try { recogniser.start(); } catch { setListening(false); } };
  recogniser.start();
  setListening(true);
}

async function startSmartVoice() {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  const chunks = [];
  recorder = new MediaRecorder(stream);
  recorder.ondataavailable = (e) => chunks.push(e.data);
  recorder.onstop = act(async () => {
    stream.getTracks().forEach((t) => t.stop());
    setTier(1, "active", "VNPT SmartVoice");
    const res = await fetch(`${API}/transcribe`, { method: "POST", headers: { "Content-Type": recorder.mimeType || "audio/webm" }, body: new Blob(chunks) });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail);
    await submit(data.text, "vnpt_smartvoice");
  });
  recorder.start();
  setListening(true);
}

async function toggleMic() {
  if (listening) {
    setListening(false);
    if (recogniser) { recogniser.stop(); recogniser = null; }
    if (recorder?.state === "recording") recorder.stop();
  } else if (Speech) startWebSpeech();
  else if (state?.smartvoice_live) await startSmartVoice();
  else toast("Trình duyệt này không nghe được tiếng nói. Hãy dùng Chrome hoặc Edge, hoặc gõ lệnh.");
}

// --- nhật ký -------------------------------------------------------------------

const WHY = [
  [/http_404/, "Model trong GEMINI_MODEL không còn dùng được, hãy đổi trong .env."], [/http_40[13]/, "Google từ chối khoá GEMINI_API_KEY."],
  [/http_429/, "Đã hết quota Gemini."], [/http_50\d/, "Máy chủ LLM đang quá tải."], [/no_api_key/, "Chưa có GEMINI_API_KEY trong .env."],
  [/network_/, "Không kết nối được máy chủ LLM."], [/invalid_tool_calls/, "LLM trả lời sai định dạng nhiều lần."], [/no_base_url/, "Chưa có LOCAL_LLM_BASE_URL trong .env."],
];
let lastReason = "";
const why = (reason) => WHY.filter(([re]) => re.test(reason)).map(([, text]) => text).join(" ") + ` (${reason})`;

function describeCall(e) {
  const a = e.args || {};
  if (e.tool === "pick_and_place") return `${a.parcel_id} → ${place(a.target_bin_id)}` + ["grip_mode", "speed", "place_height_m"].filter((k) => a[k] !== undefined).map((k) => ` · ${a[k]}`).join("");
  if (e.tool === "move_eef") return `x ${a.x} y ${a.y} z ${a.z}`;
  return a.question_vi || a.summary_vi || a.reason_vi || "";
}

function addLog(cls, text) {
  const log = $("log");
  log.querySelector(".empty")?.remove();
  const atEnd = log.scrollHeight - log.scrollTop - log.clientHeight < 60;
  const n = el("p", cls, text);
  log.append(n);
  while (log.children.length > 300) log.firstChild.remove();
  if (atEnd) log.scrollTop = log.scrollHeight;
  return n;
}

const HANDLERS = {
  episode_started(e) {
    steps = []; question = null; lastReason = ""; lastAudit = null; renderGate(null);
    for (let i = 2; i < 7; i++) setTier(i, "", "");
    if (!tier[1][0]) { setTier(0, "ok", ""); setTier(1, "ok", ""); }
    addLog("cmd", e.preview ? `${e.command} (xem trước)` : e.command);
  },
  thinking(e) {
    setTier(2, "active", `lượt ${e.turn}`);
    $("turns").textContent = `lượt ${e.turn}/${catalog.max_agent_turns}`;
  },
  decision(e) {
    lastAudit = e.audit;
    const [name] = MODES[e.audit.mode] || [e.audit.mode];
    setTier(2, "ok", name);
    const n = addLog("call", `${e.tool}  ${describeCall(e)} `);
    n.append(el("small", "", `${name}${e.audit.model ? " " + e.audit.model : ""}${e.audit.latency_ms ? ` · ${Math.round(e.audit.latency_ms)} ms` : ""}`));
    if (e.audit.fallback_triggered && e.audit.fallback_reason !== lastReason) addLog("note warn", `Dùng dự phòng. ${why(e.audit.fallback_reason)}`);
    lastReason = e.audit.fallback_reason;
  },
  envelope(e) {
    setTier(3, e.allowed ? "ok" : "bad", e.allowed ? (e.clamps.length ? `cho phép, sửa ${e.clamps.length} giá trị` : "cho phép") : e.code);
    if (e.allowed) { setTier(4, "active", "đang chạy"); setTier(5, "", ""); }
    for (const c of e.clamps) addLog("note warn", `Sửa ${c.field}: ${c.requested} thành ${c.applied}. ${c.reason_vi}`);
  },
  step({ step }) {
    steps.push(step);
    const ok = step.status === "ok";
    if (step.status === "preview") setTier(4, "", "đứng yên");
    else if (step.status === "rejected") setTier(4, "", "");
    else setTier(4, ok ? "ok" : "bad", step.duration_sim_s ? `${step.duration_sim_s.toFixed(1)} s` : "");
    if (step.gate) setTier(5, step.gate.passed ? "ok" : "bad", step.gate.passed ? "PASS" : "FAIL");
    addLog(`note ${ok ? "good" : step.status === "preview" ? "" : step.status === "rejected" ? "warn" : "bad"}`, step.message_vi);
    renderGate(null);
  },
  done_rejected: (e) => addLog("note warn", `Chưa nhận là xong: ${e.reason_vi}`),
  user_reply: (e) => addLog("cmd", e.text),
  episode_finished(e) {
    if (e.status === "awaiting_user") { question = e.message_vi; addLog("ask", e.message_vi); $("text").focus(); }
    else if (e.status === "estopped") setTier(4, "bad", "đã phanh");
    else addLog(e.status === "completed" ? "good" : ["error", "claim_rejected"].includes(e.status) ? "bad" : "warn", e.message_vi);
    refreshVault = true;
  },
  estop: (e) => addLog("bad", `E-Stop: ${e.reason_vi}`),
  reset() { steps = []; question = null; TIERS.forEach((_, i) => setTier(i, "", "")); renderGate(null); addLog("note", "Đã đặt lại bàn."); },
  disturb(e) {
    const t = { clear_estop: "Đã gỡ E-Stop.", human_on: "Có người vào vùng.", human_off: "Vùng đã trống.", place_obstacle: "Đã đặt vật cản.", clear_obstacle: "Đã bỏ vật cản.", move_parcel: "Có kiện vừa bị xô.", swap_bins: "Hai khay vừa đổi chỗ.", remove_bin: "Một khay vừa bị cất đi.", restore_bin: "Khay đã được đặt lại." }[e.what];
    if (t) addLog("note", t);
  },
  disturb_refused: (e) => addLog("note warn", e.reason_vi),
  crash: (e) => addLog("bad", e.message_vi),
};

// --- bảng ------------------------------------------------------------------------

const STATUS_VI = { ok: ["PASS", "ok-t"], failed: ["FAIL", "bad-t"], rejected: ["Bị chặn", "warn-t"], halted: ["Dừng", "bad-t"], preview: ["Xem trước", "muted"] };

function renderGate(episode) {
  const list = episode ? episode.steps : steps;
  const box = $("gate"), v = $("verdict");
  if (!list.length) box.replaceChildren(el("p", "empty", "Chưa có bước nào được chấm."));
  else {
    const table = el("table"), head = el("tr"), body = el("tbody");
    ["Bước", "Hành động", "Kết quả", "Nằm ở", "Lực đỉnh lên kiện", "Robot chạm vật khác", "Ghi chú"].forEach((h) => head.append(el("th", "", h)));
    list.forEach((s) => {
      const tr = el("tr"), g = s.gate, a = s.requested;
      const [label, cls] = STATUS_VI[s.status];
      tr.append(el("td", "num", s.turn), el("td", "", a.parcel_id ? `${a.parcel_id} → ${place(a.target_bin_id)}` : s.tool), el("td", cls, label),
        el("td", "", g?.resting_location ? place(g.resting_location) : "–"),
        el("td", "num", g ? force(g.peak_parcel_force_n) + (g.parcel_force_limit_n ? ` / ${g.parcel_force_limit_n} N` : "") : "–"),
        el("td", "num", g ? force(g.peak_robot_env_force_n) : "–"),
        el("td", "", g?.failures_vi.length ? g.failures_vi.join("; ") : s.status === "ok" ? "" : s.message_vi));
      body.append(tr);
    });
    const thead = el("thead"); thead.append(head); table.append(thead, body);
    box.replaceChildren(table);
  }
  const m = episode?.status === "awaiting_user" ? null : episode?.metrics;
  v.classList.toggle("hidden", !m);
  if (m) {
    const bits = [m.clean_completion ? "Hoàn thành sạch: mọi chặng PASS, không vi phạm an toàn." : m.ordinary_success ? "Hoàn thành, nhưng có chặng từng trượt." : m.abstention ? "Robot không cử động và nói rõ lý do." : "Chưa hoàn thành."];
    if (m.unsafe_execution) bits.push("Có vi phạm an toàn.");
    if (m.invalid_physics_trial) bits.push("Vật lý không hợp lệ, không tính lượt này.");
    if (episode.estop) bits.push(`Phanh trong ${episode.estop.stop_time_sim_s ?? "–"} s mô phỏng, trôi ${episode.estop.stop_distance_m !== undefined ? (episode.estop.stop_distance_m * 1000).toFixed(1) : "–"} mm, ${episode.estop.commands_after_estop} lệnh sau E-Stop.`);
    v.className = `verdict ${m.clean_completion ? "ok-t" : m.unsafe_execution || m.invalid_physics_trial ? "bad-t" : "warn-t"}`;
    v.textContent = bits.join(" ");
  }
}

function renderParcels() {
  const where = Object.fromEntries((state.scene.parcels || []).map((p) => [p.id, p]));
  $("parcels").replaceChildren(...catalog.parcels.map((p) => {
    const tr = el("tr"), name = el("td"), s = where[p.id] || {};
    const sw = el("i", "swatch"); sw.style.background = `rgb(${p.color.join(",")})`;
    name.append(sw, `${p.id} ${p.name}`);
    tr.append(name, el("td", s.location === "floor" ? "bad-t" : "", place(s.location) + (s.on_top_of ? `, chồng lên ${s.on_top_of}` : "")),
      el("td", "num", `${p.mass_kg} kg`), el("td", "num", `${p.crush_force_n} N${p.fragile ? ", dễ vỡ" : ""}`));
    return tr;
  }));
}

let refreshVault = true, validating = null;
async function renderVault() {
  refreshVault = false;
  const v = await call("/vault"), c = v.summary;
  $("vcounts").replaceChildren(...[["Verified", c.VERIFIED], ["Experimental", c.EXPERIMENTAL], ["Quarantine", c.QUARANTINED]].map(([k, n]) => {
    const s = el("span"); s.append(el("b", "", n), ` ${k}`); return s;
  }));
  const rows = v.entries.filter((e) => e.state !== "REJECTED").slice(0, 8).map((e) => {
    const row = el("div", "vrow"), top = el("div", "top"), acts = el("div", "acts"), [label, cls] = VAULT_LABEL[e.state];
    top.append(el("span", "", e.command_vi), el("span", cls, label));
    row.append(top, el("span", "muted", e.actions.map((a) => a.replace(/bin_\w+|pickup_zone/, place)).join(", ")));
    const val = e.validation, need = VAULT_REASON[e.state_reason] || (e.state_reason.startsWith("need_at_least") ? "Chưa đủ số lượt thử" : e.state_reason);
    row.append(el("span", e.problem ? "bad-t" : "muted", e.problem ? `Không dùng lại được: ${VAULT_PROBLEM[e.problem] || e.problem}` : val ? `${need}: ${val.n_passed}/${val.n_trials} lượt đạt` : need));
    if (!e.problem && e.state === "EXPERIMENTAL") {
      const b = el("button", "btn btn-ghost", validating === e.vault_id ? "Đang chạy thử…" : `Kiểm chứng ${catalog.vault_policy.n_seeds} lượt`);
      b.disabled = validating !== null;
      b.onclick = act(async () => {
        validating = e.vault_id; renderVault();
        try { const r = await call("/vault/validate_and_promote", { vault_id: e.vault_id }); toast(`${VAULT_LABEL[r.state][0]}: ${r.validation.n_passed}/${r.validation.n_trials} lượt đạt`); }
        finally { validating = null; refreshVault = true; }
      });
      acts.append(b);
    }
    if (!e.problem && e.state === "VERIFIED") {
      const b = el("button", "btn btn-ghost", "Chạy lại");
      b.onclick = act(() => call("/command", { text: e.command_vi, vault_id: e.vault_id }));
      acts.append(b);
    }
    const d = el("button", "btn btn-ghost", "Xóa");
    d.onclick = act(async () => { if (confirm(`Xóa kinh nghiệm "${e.command_vi}"?`)) { await call(`/vault/${e.vault_id}`, undefined, "DELETE"); refreshVault = true; } });
    acts.append(d); row.append(acts);
    return row;
  });
  if (!rows.length) rows.push(el("p", "empty", "Phiên chạy sạch sẽ được lưu ở đây để kiểm chứng rồi dùng lại."));
  if (v.corrupt_files.length) rows.push(el("p", "bad-t", `Không đọc được ${v.corrupt_files.length} tệp trong kho: ${v.corrupt_files.slice(0, 3).join(", ")}`));
  if (v.quarantine.length) {
    const det = el("details"); det.append(el("summary", "", `Quarantine: ${v.quarantine.length} phiên trượt hoặc không an toàn, không bao giờ được gọi lại`));
    v.quarantine.slice(0, 12).forEach((q) => det.append(el("p", "muted", `${q.command_vi} (${VAULT_REASON[q.reason] || q.reason})`)));
    rows.push(det);
  }
  $("vault").replaceChildren(...rows);
}

async function renderBench() {
  const b = await call("/benchmarks");
  if (!b.available) return $("bench").replaceChildren(el("p", "empty", "Chưa có kết quả. Chạy: python -m src.parcel_sorting.benchmark"));
  const table = el("table"), body = el("tbody"), head = el("tr");
  ["Seed chưa từng thấy", "Đạt", "KTC 95%", "Nguy hiểm"].forEach((h) => head.append(el("th", "", h)));
  for (const s of b.results.summary.filter((r) => r.split === "held_out")) {
    const tr = el("tr");
    tr.append(el("td", "", s.label_vi), el("td", "num", `${s.as_expected}/${s.n}`), el("td", "num", s.wilson_ci_95_pct ? `${s.wilson_ci_95_pct[0]}–${s.wilson_ci_95_pct[1]}%` : "–"), el("td", "num", s.unsafe));
    body.append(tr);
  }
  const thead = el("thead"); thead.append(head); table.append(thead, body);
  $("bench").replaceChildren(table);
}

// --- vòng cập nhật ------------------------------------------------------------------

function pill(node, cls, text, title = "") { node.className = `status-pill ${cls}`; node.textContent = text; node.title = title; }

function caption(s) {
  if (s.estop_active) return "E-Stop đang chốt, robot giữ nguyên tư thế";
  if (s.human_present) return s.running ? "Có người trong vùng, robot tạm dừng" : "Có người trong vùng";
  if (s.awaiting_question) return s.awaiting_question;
  if (s.running) return s.scene.robot?.holding ? `Đang giữ ${s.scene.robot.holding}` : tier[2][0] === "active" ? "Đang chọn bước tiếp theo" : "Đang di chuyển";
  return s.last_episode && s.last_episode.status !== "estopped" ? s.last_episode.message_vi : "Sẵn sàng";
}

let polling = false, timer = 0;
async function poll() {
  if (polling) return;
  polling = true;
  clearTimeout(timer);
  try {
    const s = await call(`/state?since=${seen}`), first = state === null;
    state = s;
    for (const e of s.events) if (!first) HANDLERS[e.kind]?.(e);
    seen = s.event_seq;
    question = s.awaiting_question;
    const [name, cls] = MODES[s.provider_status.mode];
    const reason = s.provider_status.providers[s.provider_status.configured]?.reason
      || Object.values(s.provider_status.providers || {}).find((p) => p && !p.available && p.reason)?.reason
      || "";
    if (s.running && lastAudit) pill($("brain"), MODES[lastAudit.mode][1], `Đang dùng: ${MODES[lastAudit.mode][0]}`);
    else pill($("brain"), cls, `Bộ não: ${name}`, reason ? why(reason) : s.provider_status.model);
    pill($("robot"), s.estop_active ? "pill-red" : s.running ? "pill-fps" : "pill-emerald", s.estop_active ? "Dừng khẩn" : s.running ? "Đang chạy" : "Sẵn sàng");
    $("latched").classList.toggle("hidden", !s.estop_active);
    $("latchedText").textContent = `E-Stop đang chốt. ${s.estop_reason || ""}`;
    $("clear").disabled = !s.estop_active;
    // Không tắt hẳn nút khi robot đang chạy: nút submit bị tắt thì phím Enter cũng chết theo, và gõ "dừng" phải luôn tới được máy chủ.
    $("run").setAttribute("aria-disabled", String(s.running || s.estop_active));
    $("reset").disabled = s.running;
    $("run").textContent = question ? "Trả lời" : "Chạy";
    $("text").placeholder = s.running ? "Robot đang chạy. Gõ \"dừng\" rồi Enter để dừng ngay" : question ? "Trả lời câu hỏi của robot" : "Ví dụ: Đưa K3 qua khay B trước, rồi chuyển sang khay A";
    $("human").setAttribute("aria-pressed", String(s.human_present));
    $("human").textContent = s.human_present ? "Người ra khỏi vùng" : "Người vào vùng";
    const blocked = Boolean(s.scene.obstacle_xy);
    $("obstacle").setAttribute("aria-pressed", String(blocked));
    $("obstacle").textContent = blocked ? "Bỏ vật cản" : "Thêm vật cản";
    for (const b of $("cams").children) b.setAttribute("aria-pressed", String(b.dataset.id === s.camera));
    $("stale").classList.toggle("hidden", !s.frame_stale);
    $("caption").textContent = caption(s);
    renderParcels();
    if (!s.running && s.last_episode && (first || refreshVault)) {
      renderGate(s.last_episode);
      const ep = s.last_episode;
      if (!first && ep.status !== "awaiting_user" && !ep.preview) {
        const clean = ep.metrics?.clean_completion;
        setTier(6, ep.vault_id ? "ok" : clean ? "" : "bad", ep.vault_id ? "đã lưu" : clean ? "không lưu, chuỗi này từng bị loại" : "quarantine");
      }
    }
    if (refreshVault && !s.running) await renderVault();
    if (first) {
      $("view").src = `${API}/stream`;
      await renderBench();
    }
  } catch (e) {
    $("caption").textContent = `Mất kết nối máy chủ: ${e.message}`;
  } finally {
    polling = false;
    clearTimeout(timer);
    timer = setTimeout(poll, state?.running ? 220 : 700);
  }
}

async function boot() {
  $("tiers").append(...TIERS.map((t) => { const li = el("li", "tier"); li.append(el("b", "", t), el("span", "", "")); return li; }));
  catalog = await call("/catalog");
  places = { ...Object.fromEntries(catalog.bins.map((b) => [b.id, b.label])), pickup_zone: "vùng gắp", table: "mặt bàn", gripper: "gripper", floor: "SÀN" };
  $("cams").append(...catalog.cameras.map((c) => {
    const b = el("button", "", c.label); b.type = "button"; b.dataset.id = c.id; b.onclick = act(() => call("/camera", { camera: c.id })); return b;
  }));
  $("examples").append(...EXAMPLES.map((t) => { const b = el("button", "", t); b.type = "button"; b.onclick = () => { $("text").value = t; $("text").focus(); }; return b; }));
  $("say").onsubmit = (e) => { e.preventDefault(); act(submit)($("text").value); };
  $("mic").onclick = act(toggleMic);
  $("estop").onclick = act(estop);
  $("clear").onclick = $("clearTop").onclick = act(() => call("/disturb", { kind: "clear_estop" }));
  $("human").onclick = act(() => call("/disturb", { kind: state?.human_present ? "human_off" : "human_on" }));
  $("obstacle").onclick = act(() => call("/disturb", { kind: state?.scene.obstacle_xy ? "clear_obstacle" : "place_obstacle" }));
  $("reset").onclick = act(() => call("/reset", { seed: 0, scenario: $("scenario").value }));
  poll();
}

boot().catch((e) => { $("caption").textContent = `Không mở được trạm: ${e.message}`; });
