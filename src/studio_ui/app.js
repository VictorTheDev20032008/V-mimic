(function () {
  const $ = (id) => document.getElementById(id);

  let currentSource = "webcam";   // webcam | droidcam | video
  let dcSubMode = "wifi";         // wifi | usb
  let currentRotate = 0;
  let currentCamView = "front";
  let currentSimCam = "laptop_front";
  let currentMapId = "ball_sorting";
  let currentMountMode = "fixed_bench";
  let currentZSens = 1.2;
  let selectedRollouts = 30;
  let lastRecordingId = null;
  let selectedFile = null;
  let currentSubtasks = [];

  function syncCamViewUI(view) {
    currentCamView = view;
    document.querySelectorAll("#camViewGroup .cam-view-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.view === view);
    });
    if ($("zDepthTitle")) {
      $("zDepthTitle").textContent = view === "front" ? "Front Z-Axis (Lên / Xuống)" : "Top-Down Z-Depth";
    }
    if ($("calBtnRow")) {
      $("calBtnRow").classList.toggle("hidden", view === "front");
    }
  }

  function syncSimCamUI(cam) {
    currentSimCam = cam;
    document.querySelectorAll("#simCamGroup .sim-cam-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.simcam === cam);
    });
  }

  function syncRobotModeUI(rVal) {
    const isBi = rVal === "BimanualShadow48";
    const isSingleShadow = rVal === "ShadowHand24";
    if ($("bimanualMountWrap")) $("bimanualMountWrap").classList.toggle("hidden", !isBi);
    if ($("bimanualMapWrap")) $("bimanualMapWrap").classList.toggle("hidden", !isBi);
    if ($("btnResetMap")) $("btnResetMap").classList.toggle("hidden", !isBi);
    if ($("legacyTaskWrap")) $("legacyTaskWrap").classList.toggle("hidden", isBi);
    if ($("poseBar")) $("poseBar").classList.toggle("hidden", !isSingleShadow || currentSource === "video");
    $("robotVpTitle").textContent = `MuJoCo Twin · ${robotDisplayName(rVal)}`;
  }

  function updateOrbitReadout(cam) {
    if (!cam || !$("orbitReadout")) return;
    const az = Math.round(cam.azimuth ?? 0);
    const el = Math.round(cam.elevation ?? -16);
    const d = (cam.distance ?? 0.72).toFixed(2);
    $("orbitReadout").textContent = `${az}° · ${el}° · ${d}m`;
  }

  function robotDisplayName(val) {
    if (val === "BimanualShadow48") return "Shadow Hand 48-DOF (2 Tay Cố Định)";
    if (val === "ShadowHand24") return "Shadow Hand 24-DOF (DexPilot IK)";
    if (val === "DexArm5") return "DexArm-22 (5-Finger)";
    if (val === "DexHand5") return "DexHand-16 (5-Finger)";
    return val;
  }

  // ------------------------------------------------------------------
  // 1. TOP NAVIGATION TABS
  // ------------------------------------------------------------------
  function switchTab(viewName) {
    document.querySelectorAll(".nav-tab").forEach((b) => b.classList.toggle("active", b.dataset.view === viewName));
    document.querySelectorAll(".view").forEach((v) => v.classList.toggle("active", v.id === "view-" + viewName));
    if (viewName === "subtasks") loadSubtasks();
    if (viewName === "simulation") { loadUserLibrary(); loadSimulation(); }
    if (viewName === "export") { loadSimulation(); loadBenchmarks(); }
  }

  document.querySelectorAll(".nav-tab").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.view));
  });

  // ------------------------------------------------------------------
  // 2. SOURCE SWITCHING (DROIDCAM / VIDEO / WEBCAM)
  // ------------------------------------------------------------------
  function setError(msg) {
    const el = $("captureError");
    if (!msg) { el.classList.add("hidden"); el.textContent = ""; return; }
    el.textContent = msg;
    el.classList.remove("hidden");
  }

  document.querySelectorAll(".seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentSource = btn.dataset.src;
      document.querySelectorAll(".seg-btn").forEach((b) => b.classList.toggle("active", b === btn));
      ["droidcam", "video", "webcam"].forEach((k) => {
        $("panel-" + k).classList.toggle("hidden", k !== currentSource);
      });
      const isVideo = currentSource === "video";
      $("liveStage").classList.toggle("hidden", isVideo);
      if ($("poseBar")) $("poseBar").classList.toggle("hidden", isVideo || $("selRobot").value !== "ShadowHand24");
      $("videoStage").classList.toggle("hidden", !isVideo);
      $("liveActions").classList.toggle("hidden", isVideo);
      $("liveExtras").classList.toggle("hidden", isVideo);
      $("videoActions").classList.toggle("hidden", !isVideo);
      // Tự động tối ưu góc camera, lật gương & góc nhìn 3D thuận mắt theo loại camera:
      // - Webcam Laptop -> Front + Mirror ON + góc nhìn 3D `laptop_front` (nhìn thuận mắt 2 tay đặt trước bàn!)
      // - DroidCam iPhone -> Top-Down + Mirror OFF + góc nhìn `top_down_cam`
      if (currentSource === "webcam") {
        syncCamViewUI("front");
        syncSimCamUI("laptop_front");
        if ($("chkCamMirror")) $("chkCamMirror").checked = true;
        fetch("/api/camera/settings", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ camera_view: "front", mirror: true, sim_camera: "laptop_front" }),
        }).catch(() => {});
      } else if (currentSource === "droidcam") {
        syncCamViewUI("top_down");
        syncSimCamUI(currentMountMode === "anchored_reach" ? "top_down_cam" : "hero_cam");
        if ($("chkCamMirror")) $("chkCamMirror").checked = false;
        fetch("/api/camera/settings", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ camera_view: "top_down", mirror: false, sim_camera: currentSimCam }),
        }).catch(() => {});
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

  document.querySelectorAll("#rotGroup .rot-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      currentRotate = Number(btn.dataset.rot);
      document.querySelectorAll("#rotGroup .rot-btn").forEach((b) => b.classList.toggle("active", b === btn));
      await fetch("/api/camera/settings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ rotate_deg: currentRotate }),
      }).catch(() => {});
    });
  });

  $("chkRobotMirror").addEventListener("change", async () => {
    await fetch("/api/camera/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ robot_mirror: $("chkRobotMirror").checked }),
    }).catch(() => {});
  });

  if ($("chkCamMirror")) {
    $("chkCamMirror").addEventListener("change", async () => {
      await fetch("/api/camera/settings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mirror: $("chkCamMirror").checked }),
      }).catch(() => {});
    });
  }

  if ($("inZSens")) {
    $("inZSens").addEventListener("input", () => {
      currentZSens = Number($("inZSens").value);
      $("lblZSens").textContent = `${currentZSens.toFixed(1)}x`;
      fetch("/api/camera/settings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ z_sensitivity: currentZSens }),
      }).catch(() => {});
    });
  }

  document.querySelectorAll("#camViewGroup .cam-view-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      syncCamViewUI(btn.dataset.view);
      await fetch("/api/camera/settings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ camera_view: currentCamView }),
      }).catch(() => {});
    });
  });

  document.querySelectorAll("#simCamGroup .sim-cam-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      currentSimCam = btn.dataset.simcam;
      document.querySelectorAll("#simCamGroup .sim-cam-btn").forEach((b) => b.classList.toggle("active", b === btn));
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

  // ------------------------------------------------------------------
  // 2B. INTERACTIVE 3D ORBIT / ZOOM / PAN ON MUJOCO DIGITAL TWIN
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

    // Bộ gom delta thông minh gửi tối đa ~30 Hz (0 nghẽn request, xoay 3D cực mượt!)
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
      if (!flushTimer && !flushing) {
        flushTimer = setTimeout(flushOrbit, 28);
      }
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
          const deltaScale = (prevPinchDist - curDist) / 180.0;
          queueOrbit(0, 0, deltaScale, 0, 0);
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
        // Kéo sang phải -> xoay Digital Twin sang phải; kéo xuống -> nhìn từ trên cao xuống!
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
      const step = Math.sign(e.deltaY) * 0.11;
      queueOrbit(0, 0, step, 0, 0);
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

  document.querySelectorAll("#poseBar .pose-pill").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const pid = btn.dataset.pose;
      document.querySelectorAll("#poseBar .pose-pill").forEach((b) => b.classList.toggle("active", b === btn));
      await fetch("/api/camera/demo_pose", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pose_id: pid }),
      }).catch(() => {});
      if ($("btnDisconnect").classList.contains("hidden")) {
        $("selRobot").value = "ShadowHand24";
        syncRobotModeUI("ShadowHand24");
        startLiveStream("demo_sim");
      }
    });
  });

  // 2C. CHỌN KIỂU GẮN 2 TAY TRÊN BÀN + 5 MAP 3D TƯƠNG TÁC + RESET MAP
  document.querySelectorAll("#mountModeGroup .mount-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      currentMountMode = btn.dataset.mount;
      document.querySelectorAll("#mountModeGroup .mount-btn").forEach((b) => b.classList.toggle("active", b === btn));
      await fetch("/api/camera/settings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mount_mode: currentMountMode }),
      }).catch(() => {});
    });
  });

  document.querySelectorAll("#mapGroup .map-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      currentMapId = btn.dataset.map;
      document.querySelectorAll("#mapGroup .map-btn").forEach((b) => b.classList.toggle("active", b === btn));
      await fetch("/api/camera/settings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ map_id: currentMapId }),
      }).catch(() => {});
    });
  });

  if ($("btnResetMap")) {
    $("btnResetMap").addEventListener("click", async () => {
      await fetch("/api/map/reset", { method: "POST" }).catch(() => {});
    });
  }

  $("selRobot").addEventListener("change", async () => {
    const rVal = $("selRobot").value;
    syncRobotModeUI(rVal);
    await fetch("/api/camera/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ robot: rVal }),
    }).catch(() => {});
  });

  $("selTask").addEventListener("change", async () => {
    await fetch("/api/camera/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ task: $("selTask").value }),
    }).catch(() => {});
  });

  async function calibrateZ(point) {
    setError("");
    try {
      const r = await fetch("/api/camera/calibrate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ point }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || "Không thể hiệu chuẩn");
    } catch (err) {
      setError(err.message);
    }
  }
  $("btnCalTable").addEventListener("click", () => calibrateZ("table"));
  $("btnCalHigh").addEventListener("click", () => calibrateZ("high"));
  $("btnCalReset").addEventListener("click", () => calibrateZ("reset"));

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
  // 3. REAL-TIME LIVE STREAM & RECORDING (30 FPS MJPEG)
  // ------------------------------------------------------------------
  async function startLiveStream(overrideMode) {
    setError("");
    const isDemo = overrideMode === "demo_sim";
    const btn = isDemo ? $("btnDemoLive") : $("btnConnect");
    const origText = btn.textContent;
    btn.disabled = true;
    btn.textContent = "Đang khởi chạy...";
    const payload = {
      mode: isDemo ? "demo_sim" : (currentSource === "droidcam" && dcSubMode === "wifi" ? "droidcam_wifi" : "camera_index"),
      droidcam_ip: $("dcIpInput").value.trim(),
      camera_index: Number(currentSource === "webcam" ? $("wbCamSelect").value : $("dcCamSelect").value),
      rotate_deg: currentRotate,
      mirror: !isDemo && ($("chkCamMirror") ? $("chkCamMirror").checked : (currentSource === "webcam")),
      robot: $("selRobot").value,
      task: $("selTask").value,
      map_id: currentMapId,
      mount_mode: currentMountMode,
      camera_view: currentCamView,
      sim_camera: currentSimCam,
      z_sensitivity: currentZSens,
      robot_mirror: $("chkRobotMirror").checked,
    };
    try {
      const r = await fetch("/api/camera/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await r.json();
      if (!r.ok) throw new Error(data.detail || "Không thể kết nối nguồn camera");
      const ts = Date.now();
      $("camFeed").src = `/api/stream/camera?t=${ts}`;
      $("robotFeed").src = `/api/stream/robot?t=${ts}`;
      $("robotVpTitle").textContent = `MuJoCo Twin · ${robotDisplayName($("selRobot").value)}`;
      $("btnConnect").classList.add("hidden");
      $("btnDemoLive").classList.add("hidden");
      $("btnDisconnect").classList.remove("hidden");
      $("btnRecord").disabled = false;
    } catch (err) {
      setError(err.message);
    } finally {
      btn.disabled = false;
      btn.textContent = origText;
    }
  }

  $("btnConnect").addEventListener("click", () => startLiveStream(null));
  $("btnDemoLive").addEventListener("click", () => startLiveStream("demo_sim"));

  $("btnDisconnect").addEventListener("click", async () => {
    await fetch("/api/camera/stop", { method: "POST" });
    $("btnDisconnect").classList.add("hidden");
    $("btnConnect").classList.remove("hidden");
    $("btnDemoLive").classList.remove("hidden");
    $("btnRecord").disabled = true;
    $("btnRecord").classList.remove("hidden");
    $("btnStopRecord").classList.add("hidden");
  });

  $("btnRecord").addEventListener("click", async () => {
    setError("");
    const r = await fetch("/api/record/start", { method: "POST" });
    if (r.ok) {
      $("btnRecord").classList.add("hidden");
      $("btnStopRecord").classList.remove("hidden");
    }
  });

  $("btnStopRecord").addEventListener("click", async () => {
    $("btnStopRecord").disabled = true;
    $("btnStopRecord").textContent = "Đang lưu bản quay...";
    try {
      const r = await fetch("/api/record/stop", { method: "POST" });
      const data = await r.json();
      if (!r.ok) throw new Error(data.detail || "Lỗi xuất dữ liệu");
      renderExtractionResult(data);
      // Nếu vừa quay bản thao tác 2 tay -> mở ngay bảng Zero-Code Skill Factory để đặt tên & nhân bản 30/100/300 lượt!
      if (data.recording_id && $("skillFactoryPanel")) {
        lastRecordingId = data.recording_id;
        $("skillFactoryPanel").classList.remove("hidden");
        $("sfProgressWrap").classList.add("hidden");
        $("sfDoneBar").classList.add("hidden");
        $("sfRecMeta").textContent = `Đã ghi ${data.total_frames} khung (${data.duration_sec}s) trên Map "${data.map_id}" (${data.mount_mode}) — đặt tên skill để AI nhân bản song song!`;
        if (!$("inSkillName").value.trim()) {
          const mapNames = {
            ball_sorting: "Sắp xếp bóng màu",
            kitting_bench: "Đóng bộ linh kiện",
            control_panel: "Thao tác van & nút bấm",
            pour_lab: "Rót mẫu phòng Lab",
            free_sandbox: "Kỹ năng tự do 2 tay",
          };
          $("inSkillName").value = `${mapNames[data.map_id] || "Kỹ năng tùy chỉnh"} (${new Date().toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" })})`;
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
  // 3B. ZERO-CODE SKILL FACTORY (NAME -> 30/100/300 PARALLEL ROLLOUTS -> LIBRARY)
  // ------------------------------------------------------------------
  document.querySelectorAll("#rolloutTierGroup .pose-pill").forEach((btn) => {
    btn.addEventListener("click", () => {
      selectedRollouts = Number(btn.dataset.rollouts || 30);
      document.querySelectorAll("#rolloutTierGroup .pose-pill").forEach((b) => b.classList.toggle("active", b === btn));
    });
  });

  if ($("btnCloseFactory")) {
    $("btnCloseFactory").addEventListener("click", () => $("skillFactoryPanel").classList.add("hidden"));
  }
  if ($("btnSfOpenLib")) {
    $("btnSfOpenLib").addEventListener("click", () => switchTab("simulation"));
  }

  if ($("btnRunSkillFactory")) {
    $("btnRunSkillFactory").addEventListener("click", async () => {
      const sName = ($("inSkillName").value || "").trim() || "Kỹ năng 2 tay tùy chỉnh";
      const sNotes = ($("inSkillNotes").value || "").trim();
      setError("");
      $("btnRunSkillFactory").disabled = true;
      $("sfDoneBar").classList.add("hidden");
      $("sfProgressWrap").classList.remove("hidden");
      $("sfProgressFill").style.width = "5%";
      $("sfProgressPct").textContent = "5%";
      $("sfProgressMsg").textContent = `Đang khởi chạy ${selectedRollouts} mô phỏng vật lý song song...`;

      try {
        const r = await fetch("/api/skill/process", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            recording_id: lastRecordingId,
            skill_name: sName,
            skill_notes: sNotes,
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
              $("sfDoneBar").classList.remove("hidden");
              $("sfDoneSummary").textContent = `✓ Đã xuất "${card.skill_name}": ${card.passed_rollouts}/${card.num_rollouts} PASS (${card.pass_rate_pct}%) · Điểm ${card.best_quality_score}/100 · ${card.lerobot_frames} frames LeRobot v2.1 (${card.elapsed_sec}s)`;
              if (card.files && card.files.lerobot_zip) {
                $("btnSfDownloadZip").href = `/api/files/${card.files.lerobot_zip}`;
              }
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

  // Lightweight 10 Hz live telemetry poller (zero DOM thrashing)
  async function pollTelemetry() {
    try {
      const r = await fetch("/api/status");
      const t = await r.json();
      if (t.active) {
        $("hdrFps").classList.remove("hidden");
        $("hdrFps").textContent = `${t.fps.toFixed(1)} FPS`;
        $("camStateBadge").textContent = t.recording ? `REC ${t.recorded_sec}s` : "LIVE";
        $("camStateBadge").className = t.recording ? "vp-badge rec" : "vp-badge live";
        $("robotStateBadge").textContent = t.robot_mirror ? `${t.robot_fps.toFixed(0)} Hz` : "OFF";
        $("robotStateBadge").className = t.robot_mirror ? "vp-badge live" : "vp-badge";
      } else {
        $("hdrFps").classList.add("hidden");
        $("camStateBadge").textContent = "STANDBY";
        $("camStateBadge").className = "vp-badge";
        $("robotStateBadge").textContent = "IDLE";
        $("robotStateBadge").className = "vp-badge";
      }
      const txyz = t.table_xyz || [0.06, 0.0, 0.16];
      $("telXY").textContent = `${(txyz[0] ?? 0).toFixed(2)}, ${(txyz[1] ?? 0).toFixed(2)}`;
      $("telZ").textContent = `${((txyz[2] ?? 0.16) * 100).toFixed(1)} cm`;
      $("telYaw").textContent = `${Math.round(((t.wrist_yaw ?? 0) * 180) / Math.PI)}°`;
      $("telScale").textContent = `s = ${(t.palm_scale ?? 0).toFixed(3)}`;
      $("barHeightZ").style.width = `${Math.round((t.height_ratio ?? 0.5) * 100)}%`;

      if ($("telIkMs")) $("telIkMs").textContent = `${(t.ik_ms ?? 0).toFixed(1)} ms`;
      if ($("telPinchMm")) $("telPinchMm").textContent = `${(t.min_pinch_mm ?? 85).toFixed(1)} mm`;
      const rpy = t.wrist_rpy_deg || [0, 0, 0];
      if ($("telRpy")) $("telRpy").textContent = `${Math.round(rpy[0] || 0)}°/${Math.round(rpy[1] || 0)}°/${Math.round(rpy[2] || 0)}°`;
      if (t.orbit_cam) updateOrbitReadout(t.orbit_cam);

      const gLabel = t.gesture_label || (t.gripper_closed ? "GRASP" : "OPEN");
      $("telGrip").textContent = gLabel;
      $("telGrip").className = (t.gripper_closed || gLabel.includes("PINCH") || gLabel.includes("TRIPOD")) ? "grip-tag closed" : "grip-tag";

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
    } catch {
      // ignore transient poll errors
    }
  }
  setInterval(pollTelemetry, 120);

  // ------------------------------------------------------------------
  // 4. DRAG & DROP VIDEO AUTO-EXTRACTION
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
    fd.append("task", $("selTask").value);
    fd.append("robot", $("selRobot").value);
    fd.append("camera_view", currentCamView);
    fd.append("rotate_deg", String(currentRotate));
    fd.append("max_seconds", $("inMaxSec").value);
    fd.append("voice_note", $("inVoiceNote").value.trim());
    fd.append("auto_factory", String($("chkAutoFactory").checked));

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
    $("resSource").textContent = `${res.source} · ${res.robot} (${res.task})`;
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

    // Subtle grid
    ctx.strokeStyle = "#1e293b";
    ctx.lineWidth = 1;
    for (let i = 1; i < 4; i++) {
      const y = (H / 4) * i;
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke();
    }

    const hasZ = rows[0] && rows[0].est_z_m !== undefined;
    const series = [
      { key: "wrist_x", color: "#3b82f6", label: "Wrist X", scale: 1.0 },
      { key: "wrist_y", color: "#10b981", label: "Wrist Y", scale: 1.0 },
      hasZ
        ? { key: "est_z_m", color: "#38bdf8", label: "Height Z", scale: 3.4 }
        : { key: "pinch_dist", color: "#f59e0b", label: "Pinch x4", scale: 4.0 },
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
  // 5. SUBTASKS (HITL)
  // ------------------------------------------------------------------
  async function loadSubtasks() {
    const r = await fetch("/api/subtasks");
    const data = await r.json();
    if (data.transcript?.full_text_vi) {
      $("voiceTranscriptInput").value = data.transcript.full_text_vi;
    }
    const seg = data.segmentation;
    if (!seg) return;
    $("subProvider").textContent = `${data.transcript?.provider || "VNPT SmartVoice"} · ${seg.provider}`;
    currentSubtasks = seg.subtasks || [];
    renderSubtaskTable();
  }

  function renderSubtaskTable() {
    $("subtaskBody").innerHTML = currentSubtasks.map((s, i) => `
      <tr>
        <td>${s.step_id}</td>
        <td><code>${s.skill_name}</code></td>
        <td><input type="text" data-i="${i}" data-k="instruction_vi" value="${s.instruction_vi}" /></td>
        <td><input type="text" data-i="${i}" data-k="instruction_en" value="${s.instruction_en}" /></td>
        <td style="width:95px"><input type="number" min="1" max="60" step="1" data-i="${i}" data-k="compliance_force_limit_n" value="${s.compliance_force_limit_n}" /></td>
        <td>${s.verified_by_human ? '<span class="tag-pass">APPROVED</span>' : '<span class="vp-badge">PENDING</span>'}</td>
      </tr>
    `).join("");

    $("subtaskBody").querySelectorAll("input").forEach((inp) => {
      inp.addEventListener("change", () => {
        const i = Number(inp.dataset.i), k = inp.dataset.k;
        currentSubtasks[i][k] = inp.type === "number" ? Number(inp.value) : inp.value;
      });
    });
  }

  $("btnAnalyzeVoice").addEventListener("click", async () => {
    const r = await fetch("/api/subtasks/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ task: $("selTask").value, text_vi: $("voiceTranscriptInput").value }),
    });
    const data = await r.json();
    currentSubtasks = data.segmentation?.subtasks || [];
    renderSubtaskTable();
  });

  $("btnApproveHitl").addEventListener("click", async () => {
    const r = await fetch("/api/subtasks/approve", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ subtasks: currentSubtasks }),
    });
    const data = await r.json();
    currentSubtasks = data.segmentation?.subtasks || [];
    renderSubtaskTable();
  });

  // ------------------------------------------------------------------
  // 6. THƯ VIỆN SIMULATION OUTPUT & PHYSICS GATE
  // ------------------------------------------------------------------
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
        grid.innerHTML = `<div class="card muted" style="grid-column:1/-1;">Chưa có Skill tùy chỉnh nào. Hãy sang tab <strong>Capture</strong> → chọn Map 3D → bấm <strong>● Record Thao Tác Tự Do</strong> để tạo bộ dữ liệu chuẩn tay thật đầu tiên!</div>`;
        return;
      }
      grid.innerHTML = skills.map((s) => {
        const compatTags = (s.market_compatible || []).map((c) => `<span class="lib-tag">${c}</span>`).join("");
        const mountLbl = s.mount_mode === "fixed_bench" ? "Khóa cẳng tay" : "2 Tay vươn gắp";
        const cmdSafe = (s.train_cmd || "").replace(/"/g, "&quot;");
        return `
          <div class="lib-card">
            <div class="lib-card-head">
              <div>
                <div class="lib-card-title">${s.skill_name}</div>
                <div class="lib-card-sub">Map: ${s.map_title_vi} · ${mountLbl} · ${s.created_at}</div>
              </div>
              <span class="tag-pass">${s.passed_rollouts}/${s.num_rollouts} PASS (${s.pass_rate_pct}%)</span>
            </div>
            <video controls muted loop playsinline poster="/api/files/${s.files.thumbnail}" src="/api/files/${s.files.best_video}?t=${Date.now()}"></video>
            <div class="lib-card-body">
              <div class="muted">${s.goal_summary_vi || ""}</div>
              <div class="lib-metrics">
                <div class="lib-m"><span>Chất lượng</span><strong class="emerald">${s.best_quality_score}/100</strong></div>
                <div class="lib-m"><span>LeRobot Eps</span><strong>${s.lerobot_episodes} tập</strong></div>
                <div class="lib-m"><span>Tổng Frames</span><strong>${s.lerobot_frames}</strong></div>
                <div class="lib-m"><span>Thời gian AI</span><strong>${s.elapsed_sec}s</strong></div>
              </div>
              <div class="lib-tags">${compatTags}</div>
              <div class="lib-actions">
                <a class="btn btn-emerald" href="/api/files/${s.files.lerobot_zip}" download="lerobot_v21_${s.skill_id}.zip">↓ LeRobot v2.1 (.zip)</a>
                <button type="button" class="btn btn-ghost btn-copy-train" data-cmd="${cmdSafe}">Copy lệnh lerobot-train</button>
                <a class="btn btn-ghost" href="/api/files/${s.files.audit_json}" target="_blank">Audit JSON</a>
                <button type="button" class="btn btn-ghost btn-del-skill" data-id="${s.skill_id}" style="color:#fca5a5;">✕</button>
              </div>
            </div>
          </div>
        `;
      }).join("");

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

  if ($("btnRefreshLibrary")) $("btnRefreshLibrary").addEventListener("click", loadUserLibrary);

  async function loadSimulation() {
    const r = await fetch("/api/simulation");
    const data = await r.json();
    renderShadowGrid(data.shadow);
    renderDexArmGrid(data.dexarm);
    if (!data.manifest) return;
    renderSimulation(data.manifest, data.run_prefix, data.dexhand_preview_video);
  }

  function renderShadowGrid(shadow) {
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
  }

  function renderDexArmGrid(dexarm) {
    if (!dexarm || !dexarm.demos || !dexarm.demos.length) return;
    const bm = dexarm.benchmark;
    if (bm && bm.total_trials && $("dexarmPassBadge")) {
      $("dexarmPassBadge").textContent = `${bm.total_passed}/${bm.total_trials} PASS (${bm.overall_pass_rate_pct}%)`;
    }
    $("dexarmSkillGrid").innerHTML = dexarm.demos.map((d) => `
      <div class="vid-card">
        <div class="vid-card-h">
          <span>${d.skill}</span>
          <span class="tag-pass">${d.pass_rate_pct}% · IK ${d.mean_ik_error_mm}mm</span>
        </div>
        <video controls muted loop playsinline src="/api/files/${d.video}"></video>
      </div>
    `).join("");
  }

  function renderSimulation(m, prefix, dexhandVid) {
    const qa = m.qa_report || {};
    $("skTotal").textContent = qa.total_generated ?? "-";
    $("skPass").textContent = `${qa.passed_physics_gate ?? "-"} (${qa.physical_validity_rate_pct ?? 0}%)`;
    $("skReject").textContent = qa.rejected_physics_gate ?? "-";
    $("skSaved").textContent = `$${qa.estimated_teleop_cost_saved_usd ?? 0}`;
    $("qaSummary").textContent = qa.executive_summary_vi || "";

    const vids = (m.episodes || []).filter((e) => e.video_file).slice(0, 5);
    const cardsHtml = vids.map((ep) => `
      <div class="vid-card">
        <div class="vid-card-h">
          <span>Ep #${ep.episode_id} · ${ep.robot}</span>
          <span class="${ep.status === "PASS" ? "tag-pass" : "tag-reject"}">${ep.status}</span>
        </div>
        <video controls muted loop playsinline src="/api/files/${prefix}/${ep.video_file}"></video>
      </div>
    `);
    if (dexhandVid) {
      cardsHtml.push(`
        <div class="vid-card">
          <div class="vid-card-h">
            <span>DexHand 5-Finger · 16-DoF</span>
            <span class="tag-pass">16-DOF</span>
          </div>
          <video controls muted loop playsinline src="/api/files/${dexhandVid}"></video>
        </div>
      `);
    }
    $("simVideoGrid").innerHTML = cardsHtml.join("");

    $("simAuditBody").innerHTML = (m.episodes || []).map((ep) => `
      <tr>
        <td>#${ep.episode_id}</td>
        <td>${ep.robot}</td>
        <td><span class="${ep.status === "PASS" ? "tag-pass" : "tag-reject"}">${ep.status}</span></td>
        <td>${ep.mean_tracking_error_mm}</td>
        <td>${ep.peak_contact_force_n}</td>
        <td class="muted">${ep.reject_reason || "—"}</td>
      </tr>
    `).join("");

    const diags = m.failure_diagnoses || [];
    $("failureList").innerHTML = diags.length ? diags.map((d) => `
      <div class="fail-item">
        <strong>Ep #${d.episode_id} · ${d.failure_category}</strong>
        <p style="margin:4px 0;">${d.root_cause_vi}</p>
        <p class="muted">${d.recommended_fix_vi}</p>
        <code>${JSON.stringify(d.suggested_param_patch)}</code>
      </div>
    `).join("") : `<div class="muted">Không có mẫu lỗi trong phiên này.</div>`;
  }

  $("btnRunSim").addEventListener("click", async () => {
    const robots = Array.from(document.querySelectorAll(".simRobotChk:checked")).map((c) => c.value);
    if (!robots.length) return;
    $("btnRunSim").disabled = true;
    $("btnRunSim").textContent = "Đang chạy MuJoCo...";
    try {
      const r = await fetch("/api/simulation/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          task: $("simTask").value,
          robots,
          n_episodes_per_robot: Number($("simCount").value),
        }),
      });
      const { job_id } = await r.json();
      const poll = setInterval(async () => {
        const jr = await fetch(`/api/jobs/${job_id}`);
        const job = await jr.json();
        if (job.status === "done") {
          clearInterval(poll);
          $("btnRunSim").disabled = false;
          $("btnRunSim").textContent = "Chạy Nhân bản & Physics Gate";
          renderSimulation(job.result.manifest, job.result.run_prefix);
        } else if (job.status === "error") {
          clearInterval(poll);
          $("btnRunSim").disabled = false;
          $("btnRunSim").textContent = "Chạy Nhân bản & Physics Gate";
        }
      }, 600);
    } catch {
      $("btnRunSim").disabled = false;
      $("btnRunSim").textContent = "Chạy Nhân bản & Physics Gate";
    }
  });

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
      $("exportJsonBox").textContent = JSON.stringify(data, null, 2);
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
    const dex = b.dexarm_22dof_multiskill;
    if (dex && dex.skills && $("dexBenchBody")) {
      const skOrder = ["ColorSort", "KittingPack", "PrecisionStack", "PushAlign"];
      $("dexBenchBody").innerHTML = skOrder
        .filter((k) => dex.skills[k])
        .map((k) => {
          const s = dex.skills[k];
          return `<tr><td><strong>${k}</strong></td><td><span class="tag-pass">${s.passed}/${s.trials} (${s.pass_rate_pct}%)</span></td><td>${s.mean_ik_error_mm}</td><td>${s.mean_peak_force_n}</td></tr>`;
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

  // Khởi tạo giao diện v6.0 mặc định (Webcam Laptop Front + 2 Tay Shadow 48-DOF + tải sẵn Thư viện Simulation)
  syncCamViewUI("front");
  syncRobotModeUI($("selRobot") ? $("selRobot").value : "BimanualShadow48");
  loadUserLibrary();
})();
