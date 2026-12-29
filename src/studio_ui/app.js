(function () {
  const $ = (id) => document.getElementById(id);

  function escHtml(v) {
    return String(v ?? "").replace(/[&<>"']/g, (c) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    }[c]));
  }

  const MAP_LABELS = {
    ball_sorting: "Sắp xếp bóng",
    kitting_bench: "Đóng bộ",
    control_panel: "Van & Nút",
    pour_lab: "Rót mẫu Lab",
    free_sandbox: "Bàn tự do",
  };

  let currentSource = "webcam";            // webcam | droidcam | video
  let wbSubMode = "browser";               // browser (Cloud/HTTPS WebSocket) | local (OpenCV)
  let wbFacing = "user";                   // user (Laptop front) | environment (Phone back)
  let dcSubMode = "wifi";                  // wifi | usb
  let currentRotate = 0;
  let browserStream = null;
  let browserWs = null;
  let browserLoopTimer = null;
  let browserActive = false;
  let currentCamView = "front";
  let currentSimCam = "laptop_front";
  let currentRobot = "BimanualShadow48";   // BimanualShadow48 | ShadowHand24
  let currentMapId = "ball_sorting";
  let currentMountMode = "fixed_bench";    // fixed_bench | anchored_reach
  let currentZSens = 1.2;
  let selectedRollouts = 30;
  let lastRecordingId = null;
  let selectedFile = null;
  let toastTimer = null;
  // V9.0: Web Speech API (vi-VN) live voice capture during Record
  let voiceRecog = null;
  let capturedVoiceText = "";

  function startVoiceCapture() {
    capturedVoiceText = "";
    const chk = $("chkVoiceMic");
    if (!chk || !chk.checked) return;
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) return;
    try {
      voiceRecog = new SR();
      voiceRecog.lang = "vi-VN";
      voiceRecog.continuous = true;
      voiceRecog.interimResults = true;
      if ($("voiceSubBar")) $("voiceSubBar").classList.remove("hidden");
      if ($("voiceDot")) $("voiceDot").classList.add("live");
      if ($("voiceSubText")) $("voiceSubText").textContent = "Đang nghe lời nói (vi-VN)...";
      voiceRecog.onresult = (ev) => {
        let txt = "";
        for (let i = 0; i < ev.results.length; i++) {
          txt += ev.results[i][0].transcript + " ";
        }
        capturedVoiceText = txt.trim();
        if ($("voiceSubText")) $("voiceSubText").textContent = capturedVoiceText ? `🎙️ "${capturedVoiceText}"` : "Đang nghe lời nói (vi-VN)...";
      };
      voiceRecog.onerror = () => {};
      voiceRecog.start();
    } catch {}
  }

  function stopVoiceCapture() {
    if (voiceRecog) {
      try { voiceRecog.stop(); } catch {}
      voiceRecog = null;
    }
    if ($("voiceDot")) $("voiceDot").classList.remove("live");
  }

  function showToast(msg) {
    const el = $("captureToast");
    if (!el) return;
    el.textContent = msg;
    el.classList.remove("hidden");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.add("hidden"), 2200);
  }

  function setError(msg) {
    const el = $("captureError");
    if (!el) return;
    if (!msg) { el.classList.add("hidden"); el.textContent = ""; return; }
    el.textContent = msg;
    el.classList.remove("hidden");
  }

  function updateViewportTitle() {
    if (!$("robotVpTitle")) return;
    if (currentRobot === "BimanualShadow48") {
      const mLabel = MAP_LABELS[currentMapId] || currentMapId;
      const modeLbl = currentMountMode === "fixed_bench" ? "Khóa cẳng tay" : "2 Tay vươn gắp";
      $("robotVpTitle").textContent = `MuJoCo 3D · 2 Tay 48-DOF · ${mLabel} (${modeLbl})`;
    } else {
      $("robotVpTitle").textContent = "MuJoCo 3D · Shadow Hand 24-DOF (1 Tay Cận Cảnh)";
    }
  }

  function syncCamViewUI(view) {
    currentCamView = view;
    document.querySelectorAll("#camViewGroup .cam-view-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.view === view);
    });
  }

  function syncSimCamUI(cam) {
    currentSimCam = cam;
    document.querySelectorAll("#simCamGroup .sim-cam-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.simcam === cam);
    });
  }

  function syncHandAndMapUI() {
    const isBi = currentRobot === "BimanualShadow48";
    document.querySelectorAll("#handTypeGroup .hand-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.robot === currentRobot);
    });
    document.querySelectorAll("#mountModeGroup .mount-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.mount === currentMountMode);
    });
    document.querySelectorAll("#mapGroup .map-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.map === currentMapId);
    });
    if ($("bimanualMountWrap")) $("bimanualMountWrap").classList.toggle("hidden", !isBi);
    if ($("bimanualMapWrap")) $("bimanualMapWrap").classList.toggle("hidden", !isBi);
    if ($("btnResetMap")) $("btnResetMap").classList.toggle("hidden", !isBi);
    if ($("zSensWrap")) $("zSensWrap").classList.remove("hidden");
    if ($("btnDemoLive")) {
      $("btnDemoLive").textContent = isBi ? "▶ Chạy Demo 2 Tay 48-DOF (0 Cam)" : "▶ Chạy Demo 1 Tay 24-DOF (0 Cam)";
    }
    updateViewportTitle();
  }

  function updateOrbitReadout(cam) {
    if (!cam || !$("orbitReadout")) return;
    const az = Math.round(cam.azimuth ?? 0);
    const el = Math.round(cam.elevation ?? -16);
    const d = (cam.distance ?? 0.72).toFixed(2);
    $("orbitReadout").textContent = `${az}° · ${el}° · ${d}m`;
  }

  async function postSettings(payload, feedbackMsg) {
    try {
      if ($("robotStateBadge") && (payload.map_id || payload.mount_mode || payload.robot)) {
        $("robotStateBadge").textContent = "LOADING 3D...";
      }
      const r = await fetch("/api/camera/settings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const d = await r.json();
      if (d.orbit_cam) updateOrbitReadout(d.orbit_cam);
      if (feedbackMsg) showToast(feedbackMsg);
    } catch (err) {
      setError("Không thể cập nhật cấu hình 3D: " + err.message);
    }
  }

  // ------------------------------------------------------------------
  // 1. TOP NAVIGATION TABS (3 CLEAN TABS)
  // ------------------------------------------------------------------
  function switchTab(viewName) {
    document.querySelectorAll(".nav-tab").forEach((b) => b.classList.toggle("active", b.dataset.view === viewName));
    document.querySelectorAll(".view").forEach((v) => v.classList.toggle("active", v.id === "view-" + viewName));
    if (viewName === "simulation") { loadUserLibrary(); loadShadowDemos(); }
    if (viewName === "export") { loadBenchmarks(); }
  }

  document.querySelectorAll(".nav-tab").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.view));
  });

  // ------------------------------------------------------------------
  // 2. CAMERA SOURCE SWITCHING (WEBCAM / DROIDCAM / VIDEO)
  // ------------------------------------------------------------------
  document.querySelectorAll(".seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentSource = btn.dataset.src;
      document.querySelectorAll(".seg-btn").forEach((b) => b.classList.toggle("active", b === btn));
      ["webcam", "droidcam", "video"].forEach((k) => {
        $("panel-" + k).classList.toggle("hidden", k !== currentSource);
      });
      const isVideo = currentSource === "video";
      $("liveStage").classList.toggle("hidden", isVideo);
      $("videoStage").classList.toggle("hidden", !isVideo);
      $("liveActions").classList.toggle("hidden", isVideo);
      $("liveExtras").classList.toggle("hidden", isVideo);
      $("videoActions").classList.toggle("hidden", !isVideo);

      if (currentSource === "webcam") {
        syncCamViewUI("front");
        syncSimCamUI("laptop_front");
        if ($("chkCamMirror")) $("chkCamMirror").checked = true;
        postSettings({ camera_view: "front", mirror: true, sim_camera: "laptop_front" });
      } else if (currentSource === "droidcam") {
        syncCamViewUI("top_down");
        syncSimCamUI(currentMountMode === "anchored_reach" ? "top_down_cam" : "hero_cam");
        if ($("chkCamMirror")) $("chkCamMirror").checked = false;
        postSettings({ camera_view: "top_down", mirror: false, sim_camera: currentSimCam });
      }
      setError("");
    });
  });

  document.querySelectorAll("#panel-droidcam .mini-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      dcSubMode = btn.dataset.dc;
      document.querySelectorAll("#panel-droidcam .mini-btn").forEach((b) => b.classList.toggle("active", b === btn));
      $("dcWifiBox").classList.toggle("hidden", dcSubMode !== "wifi");
      $("dcUsbBox").classList.toggle("hidden", dcSubMode !== "usb");
    });
  });

  // ------------------------------------------------------------------
  // 2B. HAND SELECTION, MOUNT LOCK MODE, 5 MAPS & CAMERA VIEW (INSTANT LIVE 3D!)
  // ------------------------------------------------------------------
  document.querySelectorAll("#handTypeGroup .hand-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentRobot = btn.dataset.robot;
      syncHandAndMapUI();
      const lbl = currentRobot === "BimanualShadow48" ? "2 Tay Shadow 48-DOF" : "1 Tay Cận 24-DOF";
      postSettings({ robot: currentRobot }, `Đã chuyển sang ${lbl}`);
    });
  });

  document.querySelectorAll("#mountModeGroup .mount-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentMountMode = btn.dataset.mount;
      syncHandAndMapUI();
      const lbl = currentMountMode === "fixed_bench" ? "Khóa cứng cẳng tay (Đốt ngón)" : "2 Tay vươn gắp trên Map";
      postSettings({ mount_mode: currentMountMode }, `Chế độ tay: ${lbl}`);
    });
  });

  document.querySelectorAll("#mapGroup .map-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentMapId = btn.dataset.map;
      syncHandAndMapUI();
      postSettings({ map_id: currentMapId }, `Đã nạp Map 3D: ${MAP_LABELS[currentMapId] || currentMapId}`);
    });
  });

  if ($("btnResetMap")) {
    $("btnResetMap").addEventListener("click", async () => {
      await fetch("/api/map/reset", { method: "POST" }).catch(() => {});
      showToast("Đã đặt lại toàn bộ vật thể trên Map");
    });
  }

  document.querySelectorAll("#simCamGroup .sim-cam-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      syncSimCamUI(btn.dataset.simcam);
      try {
        const r = await fetch("/api/camera/orbit", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ preset: currentSimCam }),
        });
        const d = await r.json();
        if (d.orbit_cam) updateOrbitReadout(d.orbit_cam);
      } catch {}
    });
  });

  document.querySelectorAll("#camViewGroup .cam-view-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      syncCamViewUI(btn.dataset.view);
      postSettings({ camera_view: currentCamView });
    });
  });

  document.querySelectorAll("#rotGroup .rot-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentRotate = Number(btn.dataset.rot);
      document.querySelectorAll("#rotGroup .rot-btn").forEach((b) => b.classList.toggle("active", b === btn));
      postSettings({ rotate_deg: currentRotate });
    });
  });

  $("chkRobotMirror").addEventListener("change", () => {
    postSettings({ robot_mirror: $("chkRobotMirror").checked });
  });

  $("chkCamMirror").addEventListener("change", () => {
    postSettings({ mirror: $("chkCamMirror").checked });
  });

  if ($("chkAutoRecall")) {
    $("chkAutoRecall").addEventListener("change", async () => {
      try {
        await fetch("/api/vault/toggle_recall", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ enabled: $("chkAutoRecall").checked }),
        });
        showToast($("chkAutoRecall").checked ? "Đã bật Tự nhận diện Kho Kinh Nghiệm" : "Đã tắt Auto-Recall");
      } catch {}
    });
  }

  document.querySelectorAll(".voice-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      if ($("inVoiceTranscript")) $("inVoiceTranscript").value = chip.dataset.voice || "";
    });
  });

  $("inZSens").addEventListener("input", () => {
    currentZSens = Number($("inZSens").value);
    $("lblZSens").textContent = `${currentZSens.toFixed(1)}x`;
    postSettings({ z_sensitivity: currentZSens });
  });

  $("inMaxSec").addEventListener("input", () => {
    $("lblMaxSec").textContent = `${$("inMaxSec").value}s`;
  });

  async function scanCameras(selectId) {
    const sel = $(selectId);
    sel.innerHTML = `<option>Đang quét...</option>`;
    try {
      const r = await fetch("/api/cameras");
      const data = await r.json();
      if (!data.cameras.length) {
        sel.innerHTML = `<option value="0">Camera 0</option><option value="1">Camera 1</option>`;
        return;
      }
      sel.innerHTML = data.cameras.map((c) => `<option value="${c.index}">${c.label}</option>`).join("");
    } catch {
      sel.innerHTML = `<option value="0">Camera 0</option><option value="1">Camera 1</option>`;
    }
  }
  $("btnScanCams").addEventListener("click", () => scanCameras("dcCamSelect"));
  $("btnScanWb").addEventListener("click", () => scanCameras("wbCamSelect"));

  // ------------------------------------------------------------------
  // 2C. INTERACTIVE 3D ORBIT / ZOOM / PAN (WORKS IMMEDIATELY ON LOAD!)
  // ------------------------------------------------------------------
  (function initDigitalTwinOrbit() {
    const vp = $("robotViewport");
    if (!vp) return;

    let dragging = false;
    let panMode = false;
    let lastX = 0;
    let lastY = 0;
    let activePointers = new Map();
    let prevPinchDist = null;

    const pending = { d_az: 0, d_el: 0, d_dist: 0, d_pan_x: 0, d_pan_y: 0 };
    let flushing = false;
    let flushTimer = null;

    async function flushOrbit() {
      flushTimer = null;
      if (flushing) return;
      if (
        Math.abs(pending.d_az) < 1e-4 &&
        Math.abs(pending.d_el) < 1e-4 &&
        Math.abs(pending.d_dist) < 1e-4 &&
        Math.abs(pending.d_pan_x) < 1e-4 &&
        Math.abs(pending.d_pan_y) < 1e-4
      ) return;
      const body = { ...pending };
      pending.d_az = pending.d_el = pending.d_dist = pending.d_pan_x = pending.d_pan_y = 0;
      flushing = true;
      try {
        const r = await fetch("/api/camera/orbit", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        });
        const d = await r.json();
        if (d.orbit_cam) updateOrbitReadout(d.orbit_cam);
      } catch {} finally {
        flushing = false;
        if (
          Math.abs(pending.d_az) > 1e-4 ||
          Math.abs(pending.d_el) > 1e-4 ||
          Math.abs(pending.d_dist) > 1e-4 ||
          Math.abs(pending.d_pan_x) > 1e-4 ||
          Math.abs(pending.d_pan_y) > 1e-4
        ) {
          scheduleFlush();
        }
      }
    }

    function scheduleFlush() {
      if (!flushTimer && !flushing) flushTimer = setTimeout(flushOrbit, 28);
    }

    function queueOrbit(dAz, dEl, dDist, dPanX, dPanY) {
      pending.d_az += dAz;
      pending.d_el += dEl;
      pending.d_dist += dDist;
      pending.d_pan_x += dPanX;
      pending.d_pan_y += dPanY;
      scheduleFlush();
    }

    vp.addEventListener("contextmenu", (e) => e.preventDefault());

    vp.addEventListener("pointerdown", (e) => {
      if (e.target.closest(".orbit-hud")) return;
      e.preventDefault();
      vp.setPointerCapture(e.pointerId);
      activePointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (activePointers.size === 1) {
        dragging = true;
        panMode = (e.button === 2) || e.shiftKey || (e.button === 1);
        lastX = e.clientX;
        lastY = e.clientY;
        vp.classList.add("dragging");
      } else if (activePointers.size === 2) {
        const pts = [...activePointers.values()];
        prevPinchDist = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
      }
    });

    vp.addEventListener("pointermove", (e) => {
      if (!activePointers.has(e.pointerId)) return;
      activePointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (activePointers.size === 2) {
        const pts = [...activePointers.values()];
        const curDist = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
        if (prevPinchDist && prevPinchDist > 4) {
          queueOrbit(0, 0, (prevPinchDist - curDist) / 180.0, 0, 0);
        }
        prevPinchDist = curDist;
        return;
      }
      if (!dragging) return;
      const dx = e.clientX - lastX;
      const dy = e.clientY - lastY;
      lastX = e.clientX;
      lastY = e.clientY;
      if (panMode || e.shiftKey) {
        const rect = vp.getBoundingClientRect();
        queueOrbit(0, 0, 0, dx / Math.max(120, rect.width), dy / Math.max(120, rect.height));
      } else {
        queueOrbit(-dx * 0.50, -dy * 0.42, 0, 0, 0);
      }
    });

    function endPtr(e) {
      activePointers.delete(e.pointerId);
      if (activePointers.size < 2) prevPinchDist = null;
      if (activePointers.size === 0) {
        dragging = false;
        vp.classList.remove("dragging");
      }
    }
    vp.addEventListener("pointerup", endPtr);
    vp.addEventListener("pointercancel", endPtr);

    vp.addEventListener("wheel", (e) => {
      e.preventDefault();
      queueOrbit(0, 0, Math.sign(e.deltaY) * 0.11, 0, 0);
    }, { passive: false });

    async function resetOrbit() {
      try {
        const r = await fetch("/api/camera/orbit", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ reset: true }),
        });
        const d = await r.json();
        if (d.orbit_cam) updateOrbitReadout(d.orbit_cam);
      } catch {}
    }

    vp.addEventListener("dblclick", (e) => {
      if (e.target.closest(".orbit-hud")) return;
      resetOrbit();
    });
    if ($("btnOrbitIn")) $("btnOrbitIn").addEventListener("click", () => queueOrbit(0, 0, -0.14, 0, 0));
    if ($("btnOrbitOut")) $("btnOrbitOut").addEventListener("click", () => queueOrbit(0, 0, 0.16, 0, 0));
    if ($("btnOrbitReset")) $("btnOrbitReset").addEventListener("click", resetOrbit);
  })();

  // ------------------------------------------------------------------
  // 3. LIVE CAMERA STREAM (BROWSER WEBSOCKET + LOCAL OPENCV) & RECORD
  // ------------------------------------------------------------------
  document.querySelectorAll("#wbModeGroup .wb-mode-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      wbSubMode = btn.dataset.wb;
      document.querySelectorAll("#wbModeGroup .wb-mode-btn").forEach((b) => b.classList.toggle("active", b === btn));
      if ($("wbBrowserBox")) $("wbBrowserBox").classList.toggle("hidden", wbSubMode !== "browser");
      if ($("wbLocalBox")) $("wbLocalBox").classList.toggle("hidden", wbSubMode !== "local");
    });
  });

  document.querySelectorAll("#wbFacingGroup .wb-face-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      wbFacing = btn.dataset.face;
      document.querySelectorAll("#wbFacingGroup .wb-face-btn").forEach((b) => b.classList.toggle("active", b === btn));
      if (wbFacing === "environment") {
        syncCamViewUI("top_down");
        if ($("chkCamMirror")) $("chkCamMirror").checked = false;
        postSettings({ camera_view: "top_down", mirror: false });
      } else {
        syncCamViewUI("front");
        if ($("chkCamMirror")) $("chkCamMirror").checked = true;
        postSettings({ camera_view: "front", mirror: true });
      }
    });
  });

  function stopBrowserWebcamStream() {
    browserActive = false;
    if (browserLoopTimer) { clearTimeout(browserLoopTimer); browserLoopTimer = null; }
    if (browserWs) {
      try { browserWs.close(); } catch {}
      browserWs = null;
    }
    if (browserStream) {
      browserStream.getTracks().forEach((t) => { try { t.stop(); } catch {} });
      browserStream = null;
    }
  }

  async function startBrowserWebcamStream() {
    stopBrowserWebcamStream();
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      throw new Error("Trình duyệt không hỗ trợ Webcam (hãy mở qua HTTPS hoặc localhost).");
    }
    const stream = await navigator.mediaDevices.getUserMedia({
      video: { width: { ideal: 480 }, height: { ideal: 360 }, facingMode: wbFacing },
      audio: false,
    });
    browserStream = stream;
    const vid = document.createElement("video");
    vid.srcObject = stream;
    vid.muted = true;
    vid.playsInline = true;
    await vid.play();

    const canvas = document.createElement("canvas");
    canvas.width = 480;
    canvas.height = 360;
    const ctx = canvas.getContext("2d");

    browserActive = true;
    let waitingAck = false;
    let useHttpFallback = false;

    const proto = location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${proto}//${location.host}/ws/camera`);
    browserWs = ws;
    ws.onmessage = () => { waitingAck = false; };
    ws.onerror = () => { useHttpFallback = true; waitingAck = false; };
    ws.onclose = () => { if (browserActive) { useHttpFallback = true; waitingAck = false; } };
    // Nếu WebSocket không mở được sau 1.8 giây (qua proxy/firewall), tự chuyển mượt sang HTTP POST fallback!
    setTimeout(() => {
      if (browserActive && ws.readyState !== WebSocket.OPEN) {
        useHttpFallback = true;
        waitingAck = false;
      }
    }, 1800);

    function tick() {
      if (!browserActive) return;
      const delay = useHttpFallback ? 60 : 38;
      if (vid.readyState >= 2 && !waitingAck) {
        ctx.drawImage(vid, 0, 0, canvas.width, canvas.height);
        canvas.toBlob(async (blob) => {
          if (!blob || !browserActive) return;
          if (!useHttpFallback && ws.readyState === WebSocket.OPEN) {
            waitingAck = true;
            try {
              ws.send(blob);
            } catch {
              useHttpFallback = true;
              waitingAck = false;
            }
            setTimeout(() => { waitingAck = false; }, 160);
          } else if (useHttpFallback) {
            waitingAck = true;
            try {
              await fetch("/api/camera/frame", { method: "POST", body: blob });
            } catch {}
            waitingAck = false;
          }
        }, "image/jpeg", 0.68);
      }
      browserLoopTimer = setTimeout(tick, delay);
    }
    tick();
  }

  window.addEventListener("beforeunload", stopBrowserWebcamStream);

  async function startLiveStream(overrideMode) {
    setError("");
    const isDemo = overrideMode === "demo_sim";
    const isBrowserCam = !isDemo && currentSource === "webcam" && wbSubMode === "browser";
    const btn = isDemo ? $("btnDemoLive") : $("btnConnect");
    const origText = btn.textContent;
    btn.disabled = true;
    btn.textContent = isBrowserCam ? "Đang mở Webcam..." : "Đang khởi chạy...";
    const modeStr = isDemo
      ? "demo_sim"
      : isBrowserCam
        ? "browser_webcam"
        : (currentSource === "droidcam" && dcSubMode === "wifi" ? "droidcam_wifi" : "camera_index");

    const payload = {
      mode: modeStr,
      droidcam_ip: $("dcIpInput").value.trim(),
      camera_index: Number(currentSource === "webcam" ? $("wbCamSelect").value : $("dcCamSelect").value),
      rotate_deg: currentRotate,
      mirror: !isDemo && $("chkCamMirror").checked,
      robot: currentRobot,
      task: "InHandCubeRotate",
      map_id: currentMapId,
      mount_mode: currentMountMode,
      camera_view: currentCamView,
      sim_camera: currentSimCam,
      z_sensitivity: currentZSens,
      robot_mirror: $("chkRobotMirror").checked,
    };
    try {
      stopBrowserWebcamStream();
      const r = await fetch("/api/camera/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await r.json();
      if (!r.ok) {
        throw new Error(data.detail || "Không thể kết nối nguồn camera");
      }
      if (isBrowserCam) {
        await startBrowserWebcamStream();
      }
      const ts = Date.now();
      $("camFeed").src = `/api/stream/camera?t=${ts}`;
      $("robotFeed").src = `/api/stream/robot?t=${ts}`;
      $("btnConnect").classList.add("hidden");
      $("btnDemoLive").classList.add("hidden");
      $("btnDisconnect").classList.remove("hidden");
      $("btnRecord").disabled = false;
      showToast(isDemo ? "Đang chạy Demo 0 Cam (30 FPS)" : (isBrowserCam ? "Đã mở Webcam Trình duyệt (Cloud Live)!" : "Đã kết nối Camera Cục bộ!"));
    } catch (err) {
      stopBrowserWebcamStream();
      fetch("/api/camera/stop", { method: "POST" }).catch(() => {});
      setError(err.message);
    } finally {
      btn.disabled = false;
      btn.textContent = origText;
    }
  }

  $("btnConnect").addEventListener("click", () => startLiveStream(null));
  $("btnDemoLive").addEventListener("click", () => startLiveStream("demo_sim"));

  $("btnDisconnect").addEventListener("click", async () => {
    stopBrowserWebcamStream();
    await fetch("/api/camera/stop", { method: "POST" });
    $("btnDisconnect").classList.add("hidden");
    $("btnConnect").classList.remove("hidden");
    $("btnDemoLive").classList.remove("hidden");
    $("btnRecord").disabled = true;
    $("btnRecord").classList.remove("hidden");
    $("btnStopRecord").classList.add("hidden");
    showToast("Đã ngắt Camera · 3D Twin vẫn sẵn sàng đổi Map & Tay");
  });

  $("btnRecord").addEventListener("click", async () => {
    setError("");
    $("btnRecord").disabled = true;
    try {
      const r = await fetch("/api/record/start", { method: "POST" });
      if (!r.ok) {
        const d = await r.json().catch(() => ({}));
        throw new Error(d.detail || "Không bắt đầu ghi được");
      }
      startVoiceCapture();
      $("btnRecord").classList.add("hidden");
      $("btnStopRecord").classList.remove("hidden");
    } catch (err) {
      setError(err.message);
    } finally {
      $("btnRecord").disabled = false;
    }
  });

  $("btnStopRecord").addEventListener("click", async () => {
    stopVoiceCapture();
    $("btnStopRecord").disabled = true;
    $("btnStopRecord").textContent = "Đang lưu bản quay...";
    try {
      const r = await fetch("/api/record/stop", { method: "POST" });
      const data = await r.json();
      if (!r.ok) throw new Error(data.detail || "Lỗi xuất dữ liệu");
      renderExtractionResult(data);
      if (data.recording_id && $("skillFactoryPanel")) {
        lastRecordingId = data.recording_id;
        $("skillFactoryPanel").classList.remove("hidden");
        $("sfProgressWrap").classList.add("hidden");
        $("sfDoneBar").classList.add("hidden");
        $("sfRecMeta").textContent = `Đã ghi ${data.total_frames} khung (${data.duration_sec}s) trên Map "${MAP_LABELS[data.map_id] || data.map_id}" — kiểm tra lời nói để AI hiểu ý định, sửa sai & lưu Kho Kinh Nghiệm!`;
        if (!$("inSkillName").value.trim()) {
          $("inSkillName").value = `${MAP_LABELS[data.map_id] || "Kỹ năng tùy chỉnh"} (${new Date().toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" })})`;
        }
        if ($("inVoiceTranscript") && capturedVoiceText) {
          $("inVoiceTranscript").value = capturedVoiceText;
        }
        $("skillFactoryPanel").scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
    } catch (err) {
      setError(err.message);
    } finally {
      $("btnStopRecord").disabled = false;
      $("btnStopRecord").textContent = "■ Dừng Record & Tạo Skill AI";
      $("btnStopRecord").classList.add("hidden");
      $("btnRecord").classList.remove("hidden");
    }
  });

  // ------------------------------------------------------------------
  // 3B. ZERO-CODE SKILL FACTORY
  // ------------------------------------------------------------------
  document.querySelectorAll("#rolloutTierGroup .pose-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      selectedRollouts = Number(btn.dataset.rollouts || 30);
      document.querySelectorAll("#rolloutTierGroup .pose-pill").forEach((b) => b.classList.toggle("active", b === btn));
    });
  });

  if ($("btnCloseFactory")) $("btnCloseFactory").addEventListener("click", () => $("skillFactoryPanel").classList.add("hidden"));
  if ($("btnSfOpenLib")) $("btnSfOpenLib").addEventListener("click", () => switchTab("simulation"));

  if ($("btnRunSkillFactory")) {
    $("btnRunSkillFactory").addEventListener("click", async () => {
      const sName = ($("inSkillName").value || "").trim() || "Kỹ năng 2 tay tùy chỉnh";
      const vTxt = ($("inVoiceTranscript") ? $("inVoiceTranscript").value : "").trim();
      const autoRep = $("chkAutoRepair") ? $("chkAutoRepair").checked : true;
      const saveVault = $("chkSaveVault") ? $("chkSaveVault").checked : true;
      setError("");
      $("btnRunSkillFactory").disabled = true;
      $("sfDoneBar").classList.add("hidden");
      $("sfProgressWrap").classList.remove("hidden");
      $("sfProgressFill").style.width = "5%";
      $("sfProgressPct").textContent = "5%";
      $("sfProgressMsg").textContent = `Đang phân tích lời nói, sửa lỗi & nhân bản ${selectedRollouts} mô phỏng...`;

      try {
        const r = await fetch("/api/skill/process", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            recording_id: lastRecordingId,
            skill_name: sName,
            skill_notes: vTxt,
            voice_transcript: vTxt,
            auto_repair: autoRep,
            save_to_vault: saveVault,
            num_rollouts: selectedRollouts,
          }),
        });
        const d = await r.json();
        if (!r.ok) throw new Error(d.detail || "Không thể khởi chạy AI Skill Factory");
        const jobId = d.job_id;
        const poll = setInterval(async () => {
          try {
            const jr = await fetch(`/api/jobs/${jobId}`);
            const job = await jr.json();
            const pct = Math.round((job.progress || 0) * 100);
            $("sfProgressFill").style.width = `${pct}%`;
            $("sfProgressPct").textContent = `${pct}%`;
            $("sfProgressMsg").textContent = job.message || "Đang nhân bản vật lý...";
            if (job.status === "done") {
              clearInterval(poll);
              $("btnRunSkillFactory").disabled = false;
              const card = job.result;
              const rep = card.repair_report || {};
              const repTag = rep.repair_applied
                ? ` · AI Sửa Sai (${rep.raw_passed ? "PASS" : "FAIL"} → ${rep.repaired_passed ? "PASS" : "Cải thiện"}, giữ ${rep.style_preservation_pct || 0}% phong cách)`
                : "";
              const vaultTag = card.vault_id ? " · Đã lưu Kho Kinh Nghiệm" : "";
              $("sfDoneBar").classList.remove("hidden");
              $("sfDoneSummary").textContent = `✓ "${card.skill_name}": ${card.passed_rollouts}/${card.num_rollouts} PASS (${card.pass_rate_pct}%) · ${card.best_quality_score}/100${repTag}${vaultTag}`;
              if (card.files && card.files.lerobot_zip) {
                $("btnSfDownloadZip").href = `/api/files/${card.files.lerobot_zip}`;
              }
              loadExperienceVault();
              loadUserLibrary();
            } else if (job.status === "error") {
              clearInterval(poll);
              $("btnRunSkillFactory").disabled = false;
              setError(job.error || "Lỗi xử lý Skill Factory");
            }
          } catch {}
        }, 300);
      } catch (err) {
        $("btnRunSkillFactory").disabled = false;
        setError(err.message);
      }
    });
  }

  // ------------------------------------------------------------------
  // 4. TELEMETRY POLLER (~8 Hz, ZERO DOM THRASHING)
  // ------------------------------------------------------------------
  let firstStatusSynced = false;
  async function pollTelemetry() {
    try {
      const r = await fetch("/api/status");
      const t = await r.json();

      // Đồng bộ UI theo trạng thái thực từ server ở lần tải trang đầu tiên
      if (!firstStatusSynced) {
        firstStatusSynced = true;
        if (t.robot_name === "BimanualShadow48" || t.robot_name === "ShadowHand24") {
          currentRobot = t.robot_name;
        }
        if (t.map_id && MAP_LABELS[t.map_id]) currentMapId = t.map_id;
        if (t.mount_mode === "fixed_bench" || t.mount_mode === "anchored_reach") currentMountMode = t.mount_mode;
        if (t.camera_view) syncCamViewUI(t.camera_view);
        if (t.sim_camera) syncSimCamUI(t.sim_camera);
        if ($("chkCamMirror") && typeof t.mirror === "boolean") $("chkCamMirror").checked = t.mirror;
        syncHandAndMapUI();
      }

      if (t.active) {
        $("hdrFps").classList.remove("hidden");
        $("hdrFps").textContent = `${(t.fps || 0).toFixed(1)} FPS`;
        $("camStateBadge").textContent = t.recording ? `REC ${t.recorded_sec}s` : "LIVE";
        $("camStateBadge").className = t.recording ? "vp-badge rec" : "vp-badge live";
      } else {
        $("hdrFps").classList.add("hidden");
        $("camStateBadge").textContent = "STANDBY";
        $("camStateBadge").className = "vp-badge";
      }

      // 3D Twin luôn hoạt động (kể cả khi chưa kết nối camera!)
      if (!t.robot_mirror) {
        $("robotStateBadge").textContent = "OFF";
        $("robotStateBadge").className = "vp-badge";
      } else if (t.robot_ready) {
        const hz = Math.round(t.robot_fps || 0);
        $("robotStateBadge").textContent = t.active ? `LIVE · ${hz} Hz` : `3D PREVIEW · ${hz} Hz`;
        $("robotStateBadge").className = "vp-badge live";
      } else {
        $("robotStateBadge").textContent = "LOADING 3D...";
        $("robotStateBadge").className = "vp-badge";
      }

      if ($("telIkMs")) $("telIkMs").textContent = `${(t.ik_ms ?? 0).toFixed(1)} ms`;
      if ($("telPinchMm")) $("telPinchMm").textContent = `${(t.min_pinch_mm ?? 85).toFixed(1)} mm`;
      if ($("telHands")) $("telHands").textContent = `${t.hands_count ?? (t.hand_detected ? 1 : 0)} / 2`;
      if ($("hdrVaultCount")) $("hdrVaultCount").textContent = String(t.vault_count ?? 0);
      if ($("chkAutoRecall") && typeof t.auto_recall_enabled === "boolean") $("chkAutoRecall").checked = t.auto_recall_enabled;
      if ($("recallBanner")) {
        if (t.recalled_skill_name) {
          const pctR = Math.round((t.recalled_confidence || 1.0) * 100);
          $("recallBanner").textContent = `RECALL ĐÃ HỌC: "${t.recalled_skill_name}" · ${pctR}%`;
          $("recallBanner").classList.remove("hidden");
        } else {
          $("recallBanner").classList.add("hidden");
        }
      }
      if ($("palmOriBadge")) {
        const ori = t.palm_orientation || "PALM UP · NGỬA";
        const deg = Math.round(t.palm_roll_deg ?? 0);
        if (ori.includes("DOWN")) {
          $("palmOriBadge").textContent = `ÚP · ${deg}°`;
          $("palmOriBadge").className = "vp-badge ori-down";
        } else if (ori.includes("SIDE")) {
          $("palmOriBadge").textContent = `NGHIÊNG · ${deg}°`;
          $("palmOriBadge").className = "vp-badge ori-side";
        } else {
          $("palmOriBadge").textContent = `NGỬA · ${deg}°`;
          $("palmOriBadge").className = "vp-badge ori-up";
        }
      }
      if (t.orbit_cam) updateOrbitReadout(t.orbit_cam);

      const gLabel = t.gesture_label || "READY · 3D LIVE";
      $("telGrip").textContent = gLabel;
      $("telGrip").className = (t.gripper_closed || gLabel.includes("PINCH") || gLabel.includes("FIST")) ? "grip-tag closed" : "grip-tag";

      const c = t.curls || {};
      $("barThumb").style.width = `${Math.round((c.thumb || 0) * 100)}%`;
      $("barIndex").style.width = `${Math.round((c.index || 0) * 100)}%`;
      $("barMiddle").style.width = `${Math.round((c.middle || 0) * 100)}%`;
      $("barRing").style.width = `${Math.round((c.ring || 0) * 100)}%`;
      $("barPinky").style.width = `${Math.round((c.pinky || 0) * 100)}%`;

      const tac = t.tactile_6 || {};
      const tacPairs = [
        ["tacThumb", tac.thumb || 0],
        ["tacIndex", tac.index || 0],
        ["tacMiddle", tac.middle || 0],
        ["tacRing", tac.ring || 0],
        ["tacPinky", tac.pinky || 0],
        ["tacPalm", tac.palm || 0],
      ];
      let maxTac = 0;
      tacPairs.forEach(([elId, val]) => {
        if (val > maxTac) maxTac = val;
        const el = $(elId);
        if (el) {
          el.textContent = val.toFixed(1);
          el.parentElement.classList.toggle("hot", val > 0.5);
        }
      });
      if ($("telTacMax")) $("telTacMax").textContent = `${maxTac.toFixed(1)} N`;
    } catch {}
  }
  pollTelemetry();
  setInterval(pollTelemetry, 140);

  // ------------------------------------------------------------------
  // 5. DRAG & DROP VIDEO UPLOAD EXTRACTION
  // ------------------------------------------------------------------
  const dz = $("dropzone");
  const fileIn = $("videoFileInput");

  function setSelectedFile(f) {
    if (!f) return;
    selectedFile = f;
    $("dzTitle").textContent = f.name;
    $("dzSub").textContent = `${(f.size / (1024 * 1024)).toFixed(2)} MB · Sẵn sàng trích xuất`;
    $("btnExtractVideo").disabled = false;
    setError("");
  }

  fileIn.addEventListener("change", () => setSelectedFile(fileIn.files[0]));
  dz.addEventListener("dragover", (e) => { e.preventDefault(); dz.classList.add("dragover"); });
  dz.addEventListener("dragleave", () => dz.classList.remove("dragover"));
  dz.addEventListener("drop", (e) => {
    e.preventDefault();
    dz.classList.remove("dragover");
    if (e.dataTransfer.files.length) setSelectedFile(e.dataTransfer.files[0]);
  });

  $("btnExtractVideo").addEventListener("click", async () => {
    if (!selectedFile) return;
    setError("");
    $("btnExtractVideo").disabled = true;
    $("uploadProgressWrap").classList.remove("hidden");
    $("uploadProgressFill").style.width = "8%";
    $("uploadProgressPct").textContent = "8%";
    $("uploadProgressMsg").textContent = "Đang tải video lên bộ xử lý...";

    const fd = new FormData();
    fd.append("file", selectedFile);
    fd.append("task", "InHandCubeRotate");
    fd.append("robot", currentRobot);
    fd.append("camera_view", currentCamView);
    fd.append("rotate_deg", String(currentRotate));
    fd.append("max_seconds", $("inMaxSec").value);
    fd.append("voice_note", $("inVoiceNote").value.trim());
    fd.append("auto_factory", "false");

    try {
      const r = await fetch("/api/extract/video", { method: "POST", body: fd });
      const { job_id } = await r.json();
      const poll = setInterval(async () => {
        const jr = await fetch(`/api/jobs/${job_id}`);
        const job = await jr.json();
        const pct = Math.round((job.progress || 0) * 100);
        $("uploadProgressFill").style.width = `${pct}%`;
        $("uploadProgressPct").textContent = `${pct}%`;
        $("uploadProgressMsg").textContent = job.message || "Đang trích xuất...";
        if (job.status === "done") {
          clearInterval(poll);
          $("btnExtractVideo").disabled = false;
          renderExtractionResult(job.result);
        } else if (job.status === "error") {
          clearInterval(poll);
          $("btnExtractVideo").disabled = false;
          setError(job.error || "Lỗi trích xuất video");
        }
      }, 300);
    } catch (err) {
      $("btnExtractVideo").disabled = false;
      setError(err.message);
    }
  });

  function renderExtractionResult(res) {
    if (!res) return;
    $("extractResultPanel").classList.remove("hidden");
    $("resSource").textContent = `${res.source} · ${res.robot}`;
    $("rkFrames").textContent = `${res.total_frames} (${res.duration_sec}s)`;
    $("rkDetect").textContent = `${res.hand_detection_rate_pct}%`;
    $("rkGrasps").textContent = res.grasp_events_detected;
    $("rkFaces").textContent = res.privacy_nd13_faces_blurred_total;

    const out = res.outputs || {};
    if (out.splitscreen_video) {
      $("resVideo").src = `/api/files/${out.splitscreen_video}?t=${Date.now()}`;
    }

    const dl = $("resDownloads");
    dl.innerHTML = "";
    const links = [
      ["CSV", out.csv_data, "btn-ghost"],
      ["JSON (21 khớp)", out.json_data, "btn-ghost"],
      ["NPZ", out.npz_episode, "btn-ghost"],
      ["Video MP4", out.splitscreen_video, "btn-ghost"],
      ["LeRobot .ZIP", out.lerobot_zip, "btn-emerald"],
    ];
    links.forEach(([label, rel, cls]) => {
      if (!rel) return;
      const a = document.createElement("a");
      a.className = `btn ${cls}`;
      a.href = `/api/files/${rel}`;
      a.download = rel.split("/").pop();
      a.textContent = `↓ ${label}`;
      dl.appendChild(a);
    });
    drawTrajectoryChart(res.frames_telemetry || []);
  }

  function drawTrajectoryChart(rows) {
    const canvas = $("trajCanvas");
    const ctx = canvas.getContext("2d");
    const W = canvas.width, H = canvas.height;
    ctx.clearRect(0, 0, W, H);
    if (!rows.length) return;
    ctx.strokeStyle = "#1e293b";
    ctx.lineWidth = 1;
    for (let i = 1; i < 4; i++) {
      const y = (H / 4) * i;
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke();
    }
    const series = [
      { key: "wrist_x", color: "#3b82f6", label: "Wrist X", scale: 1.0 },
      { key: "wrist_y", color: "#10b981", label: "Wrist Y", scale: 1.0 },
      { key: "pinch_dist", color: "#f59e0b", label: "Pinch x4", scale: 4.0 },
    ];
    series.forEach((s, si) => {
      ctx.strokeStyle = s.color;
      ctx.lineWidth = 2;
      ctx.beginPath();
      rows.forEach((r, idx) => {
        const x = (idx / Math.max(1, rows.length - 1)) * (W - 20) + 10;
        const val = Math.max(0, Math.min(1, (r[s.key] || 0) * (s.scale || 1)));
        const y = H - 24 - val * (H - 44);
        if (idx === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      });
      ctx.stroke();
      ctx.fillStyle = s.color;
      ctx.font = "600 11px Segoe UI";
      ctx.fillText(s.label, 12 + si * 78, 16);
    });
  }

  // ------------------------------------------------------------------
  // 6. KHO KINH NGHIỆM TỰ HỌC (EXPERIENCE VAULT) & THƯ VIỆN SIMULATION
  // ------------------------------------------------------------------
  async function loadExperienceVault() {
    const grid = $("experienceVaultGrid");
    if (!grid) return;
    try {
      const r = await fetch("/api/vault");
      const data = await r.json();
      const items = data.skills || [];
      const bias = data.cv_bias || {};
      if ($("hdrVaultCount")) $("hdrVaultCount").textContent = String(items.length);
      if ($("cvBiasBadge")) {
        const nS = bias.samples || 0;
        const bx = bias.arm_xyz_bias_m || [0, 0, 0];
        $("cvBiasBadge").textContent = `CV Bias: ${nS} mẫu học (${Math.round((bx[0] || 0) * 100)}/${Math.round((bx[1] || 0) * 100)}/${Math.round((bx[2] || 0) * 100)} cm)`;
      }
      if (!items.length) {
        grid.innerHTML = `<div class="card muted" style="grid-column:1/-1;">Kho Kinh Nghiệm chưa có kỹ năng nào. Quay 1 thao tác kèm lời nói (VD: "Vẫy tay chào Say Hi") để AI sửa sai &amp; ghi nhớ!</div>`;
        return;
      }
      grid.innerHTML = items.map((v) => `
        <div class="vault-card">
          <div class="vault-title">${escHtml(v.skill_name)}</div>
          <div class="vault-meta">Loại: <strong>${escHtml(v.intent_category)}</strong> · Điểm: <strong class="emerald">${escHtml(v.quality_score)}/100</strong> · ${escHtml(v.n_frames)} frames</div>
          <div class="vault-meta">${escHtml(v.repair_summary_vi || "")}</div>
          <div class="vault-actions">
            <button type="button" class="btn btn-emerald btn-play-vault" data-vid="${escHtml(v.vault_id)}" style="padding:4px 10px;font-size:11.5px;">▶ Chạy trên Tay 3D</button>
            <button type="button" class="btn btn-ghost btn-del-vault" data-vid="${escHtml(v.vault_id)}" style="padding:4px 8px;font-size:11.5px;color:#fca5a5;">✕</button>
          </div>
        </div>
      `).join("");
      grid.querySelectorAll(".btn-play-vault").forEach((b) => {
        b.addEventListener("click", async () => {
          await fetch(`/api/vault/trigger/${b.dataset.vid}`, { method: "POST" }).catch(() => {});
          switchTab("capture");
          showToast("Đang phát Quỹ Đạo Vàng từ Kho Kinh Nghiệm!");
        });
      });
      grid.querySelectorAll(".btn-del-vault").forEach((b) => {
        b.addEventListener("click", async () => {
          await fetch(`/api/vault/${b.dataset.vid}`, { method: "DELETE" }).catch(() => {});
          loadExperienceVault();
        });
      });
    } catch {}
  }

  async function loadUserLibrary() {
    const grid = $("userLibraryGrid");
    if (!grid) return;
    try {
      const r = await fetch("/api/library");
      const data = await r.json();
      const skills = data.skills || [];
      if ($("libCountBadge")) {
        $("libCountBadge").textContent = String(skills.length);
        $("libCountBadge").classList.toggle("hidden", skills.length === 0);
      }
      if (!skills.length) {
        grid.innerHTML = `<div class="card muted" style="grid-column:1/-1;">Chưa có Skill tùy chỉnh nào. Hãy sang tab <strong>Studio Capture</strong> → chọn Map 3D → bấm <strong>● Record Thao Tác Tự Do</strong> để tạo bộ dữ liệu chuẩn tay thật đầu tiên!</div>`;
        return;
      }
      grid.innerHTML = skills.map((s) => {
        const compatTags = (s.market_compatible || []).map((c) => `<span class="lib-tag">${escHtml(c)}</span>`).join("");
        const mountLbl = s.mount_mode === "fixed_bench" ? "Khóa cẳng tay" : "2 Tay vươn gắp";
        const cmdSafe = escHtml(s.train_cmd || "");
        const rep = s.repair_report || {};
        const files = s.files || {};
        const hasBefore = !!files.before_raw_video;
        const tsNow = Date.now();
        const baBar = hasBefore ? `
          <div class="ba-toggle-row">
            <button type="button" class="ba-btn active" data-src="/api/files/${escHtml(files.best_video)}?t=${tsNow}">Sau AI Sửa (Best)</button>
            <button type="button" class="ba-btn raw" data-src="/api/files/${escHtml(files.before_raw_video)}?t=${tsNow}">Trước Sửa (Bản Gốc)</button>
          </div>
        ` : "";
        const repPill = rep.repair_applied
          ? `<div class="repair-pill">AI Sửa Sai: <strong>${rep.raw_passed ? "PASS" : "FAIL"} → ${rep.repaired_passed ? "PASS" : "Cải thiện"}</strong> · Giữ phong cách <strong>${escHtml(rep.style_preservation_pct || 0)}%</strong></div>`
          : "";
        const zipBtn = files.lerobot_zip
          ? `<a class="btn btn-emerald" href="/api/files/${escHtml(files.lerobot_zip)}" download="lerobot_v21_${escHtml(s.skill_id)}.zip">↓ LeRobot v2.1 (.zip)</a>`
          : `<span class="btn btn-ghost muted" aria-disabled="true" style="opacity:0.6;cursor:default;">Không xuất (Rejected)</span>`;
        return `
          <div class="lib-card">
            <div class="lib-card-head">
              <div>
                <div class="lib-card-title">${escHtml(s.skill_name)}</div>
                <div class="lib-card-sub">Map: ${escHtml(s.map_title_vi)} · ${escHtml(mountLbl)} · ${escHtml(s.created_at)}</div>
              </div>
              <span class="tag-pass">${escHtml(s.passed_rollouts)}/${escHtml(s.num_rollouts)} PASS (${escHtml(s.pass_rate_pct)}%)</span>
            </div>
            ${baBar}
            <video controls muted loop playsinline poster="/api/files/${escHtml(files.thumbnail)}" src="/api/files/${escHtml(files.best_video)}?t=${tsNow}"></video>
            <div class="lib-card-body">
              <div class="muted">${escHtml(s.goal_summary_vi || "")}</div>
              ${repPill}
              <div class="lib-metrics">
                <div class="lib-m"><span>Chất lượng</span><strong class="emerald">${escHtml(s.best_quality_score)}/100</strong></div>
                <div class="lib-m"><span>LeRobot Eps</span><strong>${escHtml(s.lerobot_episodes)} tập</strong></div>
                <div class="lib-m"><span>Tổng Frames</span><strong>${escHtml(s.lerobot_frames)}</strong></div>
                <div class="lib-m"><span>Thời gian AI</span><strong>${escHtml(s.elapsed_sec)}s</strong></div>
              </div>
              <div class="lib-tags">${compatTags}</div>
              <div class="lib-actions">
                ${zipBtn}
                <button type="button" class="btn btn-ghost btn-copy-train" data-cmd="${cmdSafe}">Copy lệnh lerobot-train</button>
                <a class="btn btn-ghost" href="/api/files/${escHtml(files.audit_json)}" target="_blank">Audit JSON</a>
                <button type="button" class="btn btn-ghost btn-del-skill" data-id="${escHtml(s.skill_id)}" style="color:#fca5a5;">✕</button>
              </div>
            </div>
          </div>
        `;
      }).join("");

      grid.querySelectorAll(".ba-toggle-row").forEach((row) => {
        const vid = row.parentElement.querySelector("video");
        row.querySelectorAll(".ba-btn").forEach((btn) => {
          btn.addEventListener("click", () => {
            row.querySelectorAll(".ba-btn").forEach((b) => b.classList.remove("active"));
            btn.classList.add("active");
            if (vid) { vid.src = btn.dataset.src; vid.play().catch(() => {}); }
          });
        });
      });
      grid.querySelectorAll(".btn-copy-train").forEach((b) => {
        b.addEventListener("click", () => {
          navigator.clipboard?.writeText(b.dataset.cmd).catch(() => {});
          const orig = b.textContent;
          b.textContent = "✓ Đã copy!";
          setTimeout(() => { b.textContent = orig; }, 1600);
        });
      });
      grid.querySelectorAll(".btn-del-skill").forEach((b) => {
        b.addEventListener("click", async () => {
          await fetch(`/api/library/${b.dataset.id}`, { method: "DELETE" }).catch(() => {});
          loadUserLibrary();
        });
      });
    } catch {}
  }

  if ($("btnRefreshLibrary")) $("btnRefreshLibrary").addEventListener("click", () => { loadExperienceVault(); loadUserLibrary(); });

  async function loadShadowDemos() {
    try {
      const r = await fetch("/api/simulation");
      const data = await r.json();
      const shadow = data.shadow;
      if (!shadow || !shadow.demos || !shadow.demos.length || !$("shadowSkillGrid")) return;
      const bm = shadow.benchmark;
      const ood = shadow.ood;
      if (bm && bm.total_trials && $("shadowPassBadge")) {
        const oodStr = ood && ood.overall_pass_rate_pct ? ` · OOD ${ood.overall_pass_rate_pct}%` : "";
        $("shadowPassBadge").textContent = `${bm.total_passed}/${bm.total_trials} PASS (${bm.overall_pass_rate_pct}%)${oodStr}`;
      }
      $("shadowSkillGrid").innerHTML = shadow.demos.map((d) => `
        <div class="vid-card">
          <div class="vid-card-h">
            <span>${d.skill}</span>
            <span class="tag-pass">${d.pass_rate_pct}% · ${d.mean_peak_tactile_n}N</span>
          </div>
          <video controls muted loop playsinline src="/api/files/${d.video}"></video>
        </div>
      `).join("");
    } catch {}
  }

  // ------------------------------------------------------------------
  // 7. EXPORT LEROBOT & BENCHMARKS
  // ------------------------------------------------------------------
  $("btnExportLerobot").addEventListener("click", async () => {
    $("btnExportLerobot").disabled = true;
    $("btnExportLerobot").textContent = "Đang đóng gói...";
    try {
      const r = await fetch("/api/export/lerobot", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ robot_filter: $("expRobotFilter").value }),
      });
      const data = await r.json();
      // Chỉ hiện tên tệp, không hiện đường dẫn thư mục của máy chủ.
      const nameOnly = (k, v) => (["dataset_dir", "zip_path"].includes(k) ? String(v).split(/[\\/]/).pop() : v);
      $("exportJsonBox").textContent = JSON.stringify(data, nameOnly, 2);
      $("exportJsonBox").classList.remove("hidden");
      if (data.zip_url) {
        $("btnDownloadZip").href = data.zip_url;
        $("btnDownloadZip").classList.remove("hidden");
      }
    } finally {
      $("btnExportLerobot").disabled = false;
      $("btnExportLerobot").textContent = "Đóng gói LeRobot .ZIP";
    }
  });

  async function loadBenchmarks() {
    const r = await fetch("/api/benchmarks");
    const b = await r.json();
    const ab = b.ablation_closed_loop;
    if (ab) {
      const rows = [
        ["Baseline (2 mẫu gốc)", ab.baseline_raw_2_demos.unseen_success_rate_pct, "#64748b"],
        ["25 mẫu (Không Physics Gate)", ab.no_physics_gate_25_demos.unseen_success_rate_pct, "#f59e0b"],
        ["V-Mimic Full (25 mẫu + Physics Gate)", ab.vmimic_full_25_demos_physics_gate.unseen_success_rate_pct, "#10b981"],
      ];
      $("benchBars").innerHTML = rows.map(([lbl, val, col]) => `
        <div>
          <div class="b-row-head"><span>${lbl}</span><strong>${val}%</strong></div>
          <div class="b-track"><div class="b-fill" style="width:${Math.max(val, 2)}%;background:${col};"></div></div>
        </div>
      `).join("");
    }
    const sh = b.shadow_24dof_dexterous_skills;
    if (sh && sh.skills && $("shadowBenchBody")) {
      const sOrder = ["InHandCubeRotate", "ValveDialTurn", "MicroPinchInsert", "BottleTiltPour"];
      $("shadowBenchBody").innerHTML = sOrder
        .filter((k) => sh.skills[k])
        .map((k) => {
          const s = sh.skills[k];
          const sv = s.sample_verdict || {};
          const metricStr =
            sv.rotation_3d_deg !== undefined ? `Xoay ${sv.rotation_3d_deg}°` :
            sv.valve_turned_deg !== undefined ? `Vặn ${sv.valve_turned_deg}°` :
            sv.socket_xy_err_mm !== undefined ? `Sai số ${sv.socket_xy_err_mm} mm` :
            sv.beads_in_tray !== undefined ? `Rót ${sv.beads_in_tray}/${sv.total_beads} bi` : "PASS";
          return `<tr><td><strong>${k}</strong></td><td><span class="tag-pass">${s.passed}/${s.trials} (${s.pass_rate_pct}%)</span></td><td>${s.mean_peak_tactile_n} N</td><td>${metricStr}</td></tr>`;
        })
        .join("");
    }
    const ood = b.ood_robustness_t0_t3;
    if (ood) {
      const items = [
        ["T0 · Nominal Unseen", ood.T0_nominal_unseen],
        ["T1 · Friction -25%", ood.T1_friction_minus25pct],
        ["T2 · Sensor Noise 3mm", ood.T2_sensor_noise_3mm],
        ["T3 · Combined Stress", ood.T3_combined_stress],
      ];
      $("oodBody").innerHTML = items.map(([k, v]) => `
        <tr><td>${k}</td><td><strong>${v.success_rate_pct}%</strong> (${v.successes}/${v.trials})</td><td>${v.q_score_pct}%</td></tr>
      `).join("");
    }
  }

  // Khởi tạo giao diện v9.0 (Always-On Live 3D Twin + Experience Vault + Thư viện Simulation)
  syncCamViewUI("front");
  syncHandAndMapUI();
  loadExperienceVault();
  loadUserLibrary();
})();
