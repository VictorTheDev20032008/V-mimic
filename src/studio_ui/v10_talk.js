/* V-Mimic v10.1 — Speaking and pointing at the station. The server decides what was meant; this page only
   listens, sends webcam pictures to the Studio server, shows what was understood and asks for approval. */
(function () {
  const $ = (id) => document.getElementById(id);
  const station = window.V10Station;
  if (!station || !$("btnV10Mic")) return;
  const post = (path, body) => station.api(path, { method: "POST", body: JSON.stringify(body) });

  // --- Commands -------------------------------------------------------------------------------------------
  let proposalId = null;

  function showReply(text, tone) {
    const el = $("v10CommandReply");
    el.textContent = text;
    el.style.color = { good: "#34d399", bad: "#f87171", ask: "#fbbf24" }[tone] || "";
  }

  function setProposal(id) {
    proposalId = id || null;
    $("v10ApproveRow").classList.toggle("hidden", !proposalId);
  }

  async function sendCommand(text, wordAges) {
    if (!text) return;
    try {
      const res = await post("/command", { text_vi: text, word_ages_s: wordAges });
      if (res.status === "approved") return runCommand(res.proposal_id);
      if (res.status === "approved_kit") {
        kitProposalId = res.proposal_id || null;
        kitProposalAction = res.action || "pack";
        return runApprovedKit();
      }
      if (res.status === "proposed_kit") {
        setProposal(null);
        setKitProposal(res.proposal_id || null, res.action || "pack");
        showKitReply(res.message_vi || "", "ask", res.response_ms);
        showReply(res.message_vi || "", "ask");
        return;
      }
      if (res.status === "rule") {
        setProposal(null);
        setKitProposal(null, "pack");
        showReply("Đây là quy tắc dùng lâu dài, kết quả hiện ở ô bên dưới.", "ask");
        return station.sendRule({ answer_vi: text });
      }
      if (res.status !== "busy" && res.status !== "not_understood") {
        setProposal(res.proposal_id);
        setKitProposal(null, "pack");
      }
      showReply(res.message_vi, res.status === "stop" ? "bad" : res.status === "no" ? "" : "ask");
      if (res.status === "stop") station.refreshStatus();
    } catch (e) { showReply(e.message, "bad"); }
  }

  async function runCommand(id) {
    setProposal(null);
    showReply("Robot đang làm. Nói \"dừng\" hoặc bấm E-STOP để dừng ngay.", "good");
    try {
      const run = await station.withLiveView(() =>
        post("/command/run", { proposal_id: id, observation_mode: $("v10ObsMode").value }));
      if (run.passed) showReply("Đã xong. Nói \"làm ngược lại\" nếu muốn chuyển về chỗ trước.", "good");
      else showReply(run.final_mode === "ESTOP" ? 'Robot đã dừng khẩn cấp. Bấm "Xóa E-STOP" khi an toàn để chạy lại.' : `Robot chưa làm được và đã dừng an toàn (${run.final_mode}).`, "bad");
      station.refreshStatus();
    } catch (e) { showReply(e.message, "bad"); }
  }

  $("btnV10CommandSend").addEventListener("click", () => {
    sendCommand($("v10CommandInput").value.trim(), null);
    $("v10CommandInput").value = "";
  });
  $("v10CommandInput").addEventListener("keydown", (ev) => {
    if (ev.key === "Enter" && !ev.isComposing) $("btnV10CommandSend").click();
  });
  $("btnV10Approve").addEventListener("click", () => proposalId && runCommand(proposalId));
  $("btnV10Reject").addEventListener("click", () => sendCommand("hủy", null));

  // --- Microphone -----------------------------------------------------------------------------------------
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const STOP_WORD = /(^|\s)(dừng|ngừng|ngưng|stop|khẩn cấp)(?=[\s.,!]|$)/i;
  const MIC_ERRORS = {
    "not-allowed": "Trình duyệt chưa cho dùng micro.",
    "service-not-allowed": "Trình duyệt này không cho dùng nhận giọng nói.",
    "audio-capture": "Không tìm thấy micro.",
    network: "Không kết nối được dịch vụ nhận giọng nói. Anh/chị gõ lệnh vào ô ở trên.",
  };
  let mic = null;
  let wordSeen = []; // when each word of the sentence being said first showed up
  let stopSent = false;

  function setMic(on) {
    $("btnV10Mic").textContent = on ? "Tắt micro" : "Bật micro";
    $("btnV10Mic").setAttribute("aria-pressed", String(on));
    $("v10Heard").textContent = on ? "Đang nghe..." : "";
  }

  function stopMic() {
    const old = mic;
    mic = null;
    if (old) old.abort();
    setMic(false);
  }

  function onSpeech(ev) {
    const now = performance.now();
    let unfinished = "";
    for (let i = ev.resultIndex; i < ev.results.length; i++) {
      const text = ev.results[i][0].transcript.normalize("NFC").trim();
      if (!ev.results[i].isFinal) { unfinished += ` ${text}`; continue; }
      const words = text.split(/\s+/).filter(Boolean);
      const ages = words.map((_, k) => (now - (wordSeen[k] ?? now)) / 1000);
      wordSeen = wordSeen.slice(words.length);
      stopSent = false;
      $("v10Heard").textContent = `Nghe được: "${text}"`;
      sendCommand(text, ages);
    }
    unfinished = unfinished.trim();
    if (!unfinished) return;
    const n = unfinished.split(/\s+/).length;
    while (wordSeen.length < n) wordSeen.push(now);
    $("v10Heard").textContent = `Đang nghe: ${unfinished}`;
    if (STOP_WORD.test(unfinished) && !stopSent) { // do not wait for the end of the sentence
      stopSent = true;
      sendCommand("dừng", null);
    }
  }

  function startMic() {
    if (!Recognition) return showReply("Trình duyệt này không nhận giọng nói. Dùng Chrome hoặc Edge, hoặc gõ lệnh.", "bad");
    const rec = new Recognition();
    rec.lang = "vi-VN";
    rec.continuous = true;
    rec.interimResults = true;
    rec.onresult = onSpeech;
    rec.onerror = (ev) => {
      if (mic !== rec || !MIC_ERRORS[ev.error]) return; // silence and aborts are normal
      stopMic();
      showReply(MIC_ERRORS[ev.error], "bad");
    };
    rec.onend = () => { // the browser ends long sessions by itself
      wordSeen = [];
      stopSent = false;
      if (mic === rec) setTimeout(() => { if (mic === rec) rec.start(); }, 250);
    };
    mic = rec;
    rec.start();
    setMic(true);
  }

  $("btnV10Mic").addEventListener("click", () => (mic ? stopMic() : startMic()));

  // --- Webcam pointing ------------------------------------------------------------------------------------
  const video = $("v10Webcam");
  const marks = $("v10WebcamMarks");
  let webcam = null;
  let corners = []; // clicked corners of the mat; pictures are sent only once the mat is known
  let ready = false;

  function drawMarks() {
    const g = marks.getContext("2d");
    g.clearRect(0, 0, marks.width, marks.height);
    if ($("v10PointMode").value !== "mat") return;
    g.fillStyle = g.strokeStyle = "#fbbf24";
    g.lineWidth = 4;
    g.font = "bold 28px sans-serif";
    g.beginPath();
    corners.forEach(([x, y], i) => g[i ? "lineTo" : "moveTo"](x * marks.width, y * marks.height));
    if (corners.length === 4) g.closePath();
    g.stroke();
    corners.forEach(([x, y], i) => g.fillText(String(i + 1), x * marks.width + 8, y * marks.height - 8));
  }

  function drawPointer(seen) {
    const canvas = $("v10PointOverlay");
    const w = (canvas.width = canvas.clientWidth);
    const h = (canvas.height = canvas.clientHeight);
    if (!seen || !seen.cursor) return;
    // The live picture is two 4:3 pictures side by side; the overhead one is on the right.
    const scale = Math.min(w / 8, h / 3);
    const left = (w - 8 * scale) / 2 + 4 * scale;
    const top = (h - 3 * scale) / 2;
    const at = ([u, v]) => [left + u * 4 * scale, top + v * 3 * scale];
    const g = canvas.getContext("2d");
    const ring = (p, r, colour, width) => {
      g.strokeStyle = colour;
      g.lineWidth = width;
      g.beginPath();
      g.arc(p[0], p[1], r, 0, 2 * Math.PI);
      g.stroke();
    };
    if (seen.held) seen.on.forEach((spot) => ring(at(spot.at), (spot.kind === "tray" ? 0.3 : 0.17) * scale, "#fbbf24", 3));
    ring(at(seen.cursor), 7, seen.held ? "#fbbf24" : "#ffffff", 3);
  }

  function pointHint(seen) {
    if (!seen.hand) return "Chưa thấy bàn tay. Đưa một ngón trỏ vào khung hình.";
    if (!seen.cursor) return "Tay đang ở ngoài vùng bàn.";
    const names = seen.on.map((s) => s.label).join(", ");
    if (!names) return "Chưa chỉ vào món hay khay nào.";
    return seen.held ? `Đang chỉ: ${names}` : `Giữ yên để chọn: ${names}`;
  }

  async function setMode() {
    const mat = $("v10PointMode").value === "mat";
    video.style.transform = mat ? "" : "scaleX(-1)";
    marks.style.cursor = mat ? "crosshair" : "";
    $("btnV10Corners").classList.toggle("hidden", !mat);
    corners = [];
    ready = false;
    drawMarks();
    drawPointer(null);
    if (mat) $("v10PointHint").textContent = "Bấm lần lượt vào 4 góc số 1, 2, 3, 4 của tấm lót trên hình webcam.";
    else { await post("/point/corners", { corners: null }); ready = true; }
  }

  marks.addEventListener("click", async (ev) => {
    if ($("v10PointMode").value !== "mat" || corners.length >= 4) return;
    const box = marks.getBoundingClientRect();
    corners.push([(ev.clientX - box.left) / box.width, (ev.clientY - box.top) / box.height]);
    drawMarks();
    if (corners.length < 4) return;
    try {
      await post("/point/corners", { corners });
      ready = true;
    } catch (e) {
      corners = [];
      drawMarks();
      $("v10PointHint").textContent = `${e.message} Bấm lại từ góc số 1.`;
    }
  });

  async function watchHand(stream) {
    const shot = document.createElement("canvas");
    shot.width = 640;
    shot.height = 480;
    while (webcam === stream) {
      const pause = new Promise((done) => setTimeout(done, 70));
      if (ready && video.readyState >= 2) {
        shot.getContext("2d").drawImage(video, 0, 0, shot.width, shot.height);
        const jpeg = await new Promise((done) => shot.toBlob(done, "image/jpeg", 0.8));
        try {
          const seen = await station.api("/point/frame", { method: "POST", body: jpeg, headers: { "Content-Type": "image/jpeg" } });
          if (webcam === stream && ready) {
            drawPointer(seen);
            $("v10PointHint").textContent = pointHint(seen);
          }
        } catch (e) { $("v10PointHint").textContent = e.message; }
      }
      await pause;
    }
  }

  function setPointButton(on) {
    $("btnV10Point").textContent = on ? "Tắt chỉ tay" : "Bật chỉ tay";
    $("btnV10Point").setAttribute("aria-pressed", String(on));
    $("v10WebcamBox").classList.toggle("hidden", !on);
  }

  function stopWebcam() {
    if (webcam) webcam.getTracks().forEach((t) => t.stop());
    webcam = null;
    video.srcObject = null;
    drawPointer(null);
    setPointButton(false);
  }

  async function startWebcam() {
    $("btnV10Point").disabled = true;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 }, audio: false });
      webcam = stream;
      video.srcObject = stream;
      setPointButton(true);
      await video.play();
      await setMode();
      watchHand(stream);
    } catch (e) {
      stopWebcam();
      showReply(
        e.name === "NotAllowedError" ? "Trình duyệt chưa cho dùng webcam."
          : e.name === "NotReadableError" ? "Webcam đang được dùng ở nơi khác. Tắt webcam ở tab Studio Capture rồi thử lại."
            : `Không mở được webcam: ${e.message}`, "bad");
    } finally { $("btnV10Point").disabled = false; }
  }

  $("btnV10Point").addEventListener("click", () => (webcam ? stopWebcam() : startWebcam()));
  $("v10PointMode").addEventListener("change", () => webcam && setMode());
  $("btnV10Corners").addEventListener("click", setMode);

  // --- 3-Item Equipment Kit MVP (Round 2: Speak + Point + Fallback Click Picker) -------------------------
  let kitProposalId = null;
  let kitProposalAction = "pack";

  function setKitProposal(id, action) {
    kitProposalId = id || null;
    kitProposalAction = action || "pack";
    const btn = $("btnV10KitRun");
    if (btn) {
      btn.classList.toggle("hidden", !kitProposalId);
      btn.textContent = kitProposalAction === "return" ? "Đồng ý trả gói" : "Đồng ý xếp gói";
    }
    if (kitProposalId) {
      const kitTab = document.querySelector('[data-v10-tab="kit"]');
      if (kitTab) kitTab.click();
    }
  }

  function showKitReply(text, tone, latencyMs) {
    const el = $("v10KitReply");
    if (el) {
      el.textContent = text;
      el.style.color = { good: "#34d399", bad: "#f87171", ask: "#fbbf24" }[tone] || "";
    }
    const lat = $("v10KitLatency");
    if (lat && typeof latencyMs === "number") {
      lat.textContent = `Phản hồi đề xuất: ${latencyMs.toFixed(1)} ms · 0 chuyển động trước xác nhận`;
    }
  }

  function selectedKitItems() {
    const out = [];
    document.querySelectorAll("[data-kit-item]").forEach((b) => {
      if (b.getAttribute("aria-pressed") === "true") out.push(b.dataset.kitItem);
    });
    return out;
  }

  async function refreshSavedKits() {
    const box = $("v10SavedKits");
    if (!box) return;
    try {
      const data = await station.api("/kits");
      const kits = data.kits || [];
      if (!kits.length) {
        box.textContent = "Chưa có gói đã lưu.";
        return;
      }
      box.textContent = `Gói đã lưu (${kits.length}): ` + kits.map((k) => `${k.kit_name} [${(k.items || []).length} món]`).join(" · ");
    } catch {}
  }

  async function proposeKit(opts) {
    try {
      const res = await post("/kit/propose", opts);
      setKitProposal(res.proposal_id || null, res.action || "pack");
      showKitReply(res.message_vi || "", res.status === "proposed_kit" ? "ask" : res.status === "stop" ? "bad" : "ask", res.response_ms);
      if (res.status === "stop") station.refreshStatus();
    } catch (e) { showKitReply(e.message, "bad"); }
  }

  async function runApprovedKit() {
    if (!kitProposalId) return;
    const pid = kitProposalId;
    const act = kitProposalAction;
    setKitProposal(null, "pack");
    const runMsg = act === "return" ? "Đang trả gói về chỗ cũ qua SafeExecutionBoundary..." : "Đang xếp gói qua SafeExecutionBoundary...";
    showKitReply(runMsg, "good");
    showReply(runMsg, "good");
    try {
      const out = await station.withLiveView(() => post("/kit/run", {
        proposal_id: pid,
        observation_mode: $("v10ObsMode").value,
      }));
      const tone = out.all_passed ? "good" : "bad";
      const doneMsg = `${out.action === "return" ? "Trả gói" : "Xếp gói"} ${out.kit_name}: ${out.completed_count}/${out.total_items} món đạt (${out.final_mode}, đỉnh ${out.peak_transient_force_n} N).`;
      showKitReply(doneMsg, tone);
      showReply(doneMsg, tone);
      station.refreshStatus();
      refreshSavedKits();
    } catch (e) {
      showKitReply(e.message, "bad");
      showReply(e.message, "bad");
    }
  }

  document.querySelectorAll("[data-kit-item]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const on = btn.getAttribute("aria-pressed") === "true";
      const next = !on;
      btn.setAttribute("aria-pressed", String(next));
      btn.classList.toggle("active", next);
      const raw = btn.textContent.replace(/^✓\s*/, "");
      btn.textContent = next ? `✓ ${raw}` : raw;
    });
  });

  if ($("btnV10KitPropose")) {
    $("btnV10KitPropose").addEventListener("click", () => {
      const cmdBox = $("v10CommandInput");
      const typed = (cmdBox && cmdBox.value.trim()) || "";
      if (typed) {
        proposeKit({
          text_vi: typed,
          kit_name: null,
          items: null,
          tray_id: null,
          action: null,
        });
        cmdBox.value = "";
        return;
      }
      const items = selectedKitItems();
      proposeKit({
        text_vi: "",
        kit_name: ($("v10KitName") && $("v10KitName").value.trim()) || "Gói Gia đình",
        items: items.length ? items : null,
        tray_id: $("v10KitTray") ? $("v10KitTray").value : "tray_red",
        action: "pack",
      });
    });
  }
  if ($("btnV10KitRun")) $("btnV10KitRun").addEventListener("click", runApprovedKit);
  if ($("btnV10KitReturn")) {
    $("btnV10KitReturn").addEventListener("click", () => proposeKit({
      text_vi: "Làm ngược lại trả gói về chỗ cũ",
      action: "return",
    }));
  }

  if ($("btnV10PresetConflict")) {
    $("btnV10PresetConflict").addEventListener("click", async () => {
      const btn = $("btnV10PresetConflict");
      btn.disabled = true;
      try {
        const st = await station.api("/status");
        let taughtTray = st.skill_summary && st.skill_summary.tray_id;
        if (!st.has_skill) {
          showReply("Chưa có bài dạy — đang tự dạy nhanh Modem → Khay Đỏ trước khi thử mâu thuẫn...", "ask");
          await post("/demonstrate", {
            obj_id: "vnpt_modem",
            tray_id: "tray_red",
            instruction_vi: "Đặt modem vào khay đỏ",
            train_act_mini: false,
          });
          taughtTray = "tray_red";
          await station.refreshStatus();
        }
        const conflictCmd = taughtTray === "tray_blue" ? "Từ nay luôn đặt vào khay đỏ" : "Từ nay luôn đặt vào khay xanh";
        const box = $("v10CommandInput");
        if (box) box.value = conflictCmd;
        await sendCommand(conflictCmd, null);
      } catch (e) {
        showReply(e.message, "bad");
      } finally {
        btn.disabled = false;
      }
    });
  }
  if ($("btnV10PresetFamilyKit")) {
    $("btnV10PresetFamilyKit").addEventListener("click", () => proposeKit({
      text_vi: "Gói Gia đình gồm modem, nguồn và cáp bỏ vào khay đỏ",
      kit_name: "Gói Gia đình",
      items: ["vnpt_modem", "power_adapter", "cable_pack"],
      tray_id: "tray_red",
      action: "pack",
    }));
  }
  if ($("btnV10PresetEstop")) {
    $("btnV10PresetEstop").addEventListener("click", async () => {
      try {
        await post("/disturb", { kind: "e_stop" });
        setKitProposal(null, "pack");
        setProposal(null);
        showKitReply('Đã chốt E-STOP khẩn cấp. Bấm "Xóa E-STOP" khi an toàn để chạy lại.', "bad");
        station.refreshStatus();
      } catch (e) { showKitReply(e.message, "bad"); }
    });
  }

  // Leaving the station tab turns both off.
  document.querySelectorAll(".nav-tab").forEach((btn) => btn.addEventListener("click", () => {
    if (btn.dataset.view === "v10") { refreshSavedKits(); return; }
    if (mic) stopMic();
    if (webcam) stopWebcam();
  }));
})();
