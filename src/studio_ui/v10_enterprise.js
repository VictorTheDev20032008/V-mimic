/* V-Mimic v10.3 — B2B Non-Tech Technician UX, Custom SKU Manager, Human Camera/Video Bridge & LeRobot Factory */
(function () {
  const $ = (id) => document.getElementById(id);
  const station = window.V10Station;
  if (!station) return;

  const COLOR_HEX = {
    ivory_led: "#f1f5f9",
    charcoal_dark: "#475569",
    amber_orange: "#f59e0b",
    cyan_teal: "#06b6d4",
    emerald_green: "#10b981",
    magenta_violet: "#a855f7",
  };

  let camDemoStream = null;
  let camDemoTimer = null;
  let camDemoBusy = false;

  function setWorkbenchTab(tabName) {
    document.querySelectorAll("[data-v10-tab]").forEach((btn) => {
      const on = btn.dataset.v10Tab === tabName;
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-selected", String(on));
    });
    document.querySelectorAll("[data-v10-pane]").forEach((pane) => {
      pane.classList.toggle("active", pane.dataset.v10Pane === tabName);
    });
  }

  function setTeachSubMode(modeName) {
    document.querySelectorAll("[data-teach-mode]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.teachMode === modeName);
    });
    document.querySelectorAll("[data-teach-pane]").forEach((pane) => {
      pane.classList.toggle("active", pane.dataset.teachPane === modeName);
    });
  }

  function setRoleMode(isEngineer) {
    const view = $("view-v10");
    if (!view) return;
    view.classList.toggle("eng-mode", !!isEngineer);
    if ($("btnV10ModeNontech")) $("btnV10ModeNontech").classList.toggle("active", !isEngineer);
    if ($("btnV10ModeEngineer")) $("btnV10ModeEngineer").classList.toggle("active", !!isEngineer);
    if (isEngineer) {
      setWorkbenchTab("eng");
    } else {
      const engActive = document.querySelector('[data-v10-pane="eng"].active');
      if (engActive) setWorkbenchTab("teach");
    }
  }

  function syncSelectWithSkus(selectEl, items) {
    if (!selectEl || !Array.isArray(items) || !items.length) return;
    const prev = selectEl.value;
    selectEl.textContent = "";
    items.forEach((it) => {
      const opt = document.createElement("option");
      opt.value = it.sku_id;
      opt.textContent = `${it.label_vi} (${it.shape === "cylinder" ? "Trụ" : "Hộp"} · <=${it.force_limit_n}N)`;
      selectEl.appendChild(opt);
    });
    if (items.some((it) => it.sku_id === prev)) selectEl.value = prev;
  }

  function syncKitChipsWithSkus(items) {
    const box = $("v10KitChips");
    if (!box || !Array.isArray(items) || !items.length) return;
    box.textContent = "";
    items.slice(0, 6).forEach((it, idx) => {
      const btn = document.createElement("button");
      btn.type = "button";
      const on = idx < Math.min(3, items.length);
      btn.className = on ? "voice-chip active" : "voice-chip";
      btn.dataset.kitItem = it.sku_id;
      btn.setAttribute("aria-pressed", String(on));
      btn.textContent = (on ? "✓ " : "") + it.label_vi;
      btn.addEventListener("click", () => {
        const cur = btn.getAttribute("aria-pressed") === "true";
        const nxt = !cur;
        btn.setAttribute("aria-pressed", String(nxt));
        btn.classList.toggle("active", nxt);
        btn.textContent = (nxt ? "✓ " : "") + it.label_vi;
      });
      box.appendChild(btn);
    });
  }

  function renderSkuList(profile, canDelete) {
    const box = $("v10SkuList");
    if (!box) return;
    box.textContent = "";
    const items = (profile && profile.items) || [];
    items.forEach((it) => {
      const pill = document.createElement("span");
      pill.className = "v10-sku-pill";

      const dot = document.createElement("span");
      dot.className = "v10-sku-dot";
      dot.style.background = COLOR_HEX[it.color_slot] || "#94a3b8";
      pill.appendChild(dot);

      const txt = document.createElement("span");
      const dimStr = it.shape === "cylinder"
        ? `Ø${it.width_mm}×${it.height_mm}mm`
        : `${it.length_mm}×${it.width_mm}×${it.height_mm}mm`;
      txt.textContent = `${it.label_vi} (${dimStr}, ${it.force_limit_n}N)`;
      pill.appendChild(txt);

      if (canDelete && items.length > 1) {
        const del = document.createElement("button");
        del.type = "button";
        del.className = "v10-sku-del";
        del.title = "Xóa SKU này khỏi dây chuyền";
        del.textContent = "×";
        del.addEventListener("click", async () => {
          try {
            await station.api(`/skus/item/${encodeURIComponent(it.sku_id)}`, { method: "DELETE" });
            station.setMsg(`Đã xóa SKU '${it.label_vi}' khỏi dây chuyền.`, false);
            await refreshSkus();
            station.refreshStatus();
          } catch (e) {
            station.setMsg(e.message, true);
          }
        });
        pill.appendChild(del);
      }
      box.appendChild(pill);
    });
  }

  async function refreshSkus() {
    try {
      const data = await station.api("/skus");
      const sel = $("v10LineProfileSelect");
      if (sel && Array.isArray(data.profiles)) {
        sel.textContent = "";
        data.profiles.forEach((p) => {
          const opt = document.createElement("option");
          opt.value = p.profile_id;
          opt.textContent = p.name_vi;
          sel.appendChild(opt);
        });
        sel.value = data.active_profile_id;
      }
      const prof = data.active_profile;
      if (prof && Array.isArray(prof.items)) {
        renderSkuList(prof, true);
        syncSelectWithSkus($("v10ObjSelect"), prof.items);
        syncSelectWithSkus($("v10DsObjSelect"), prof.items);
        syncKitChipsWithSkus(prof.items);
        const used = new Set(prof.items.map((it) => it.color_slot));
        const colSel = $("v10SkuColor");
        if (colSel) {
          const firstFree = Array.from(colSel.options).find((o) => !used.has(o.value));
          if (firstFree) colSel.value = firstFree.value;
        }
      }
    } catch (_) {}
  }

  function renderDatasetList(datasets) {
    const box = $("v10DsList");
    if (!box) return;
    box.textContent = "";
    if (!Array.isArray(datasets) || !datasets.length) {
      const empty = document.createElement("div");
      empty.className = "muted";
      empty.style.fontSize = "11.5px";
      empty.textContent = "Chưa có bộ dữ liệu LeRobot v2.1 nào được sinh trong phiên này.";
      box.appendChild(empty);
      return;
    }
    datasets.slice(0, 6).forEach((ds) => {
      const row = document.createElement("div");
      row.className = "v10-ds-row";

      const meta = document.createElement("div");
      const title = document.createElement("strong");
      title.textContent = `${ds.sku_label_vi || ds.sku_id} · ${ds.passed_episodes}/${ds.attempted_episodes} ep sạch (${ds.tier_mix})`;
      const sub = document.createElement("div");
      sub.className = "muted";
      sub.textContent = `Time-to-Dataset: ${ds.time_to_dataset_sec}s (${ds.throughput_eps_per_min} ep/phút) · ${ds.total_frames} frames · ${ds.zip_size_kb} KB`;
      meta.appendChild(title);
      meta.appendChild(sub);
      row.appendChild(meta);

      const links = document.createElement("div");
      links.className = "v10-ds-links";
      const aZip = document.createElement("a");
      aZip.className = "btn btn-emerald";
      aZip.style.padding = "5px 9px";
      aZip.style.fontSize = "11.5px";
      aZip.style.textDecoration = "none";
      aZip.href = ds.download_zip_url;
      aZip.textContent = "↓ LeRobot v2.1 (.zip)";
      links.appendChild(aZip);

      const aJson = document.createElement("a");
      aJson.className = "btn btn-ghost";
      aJson.style.padding = "5px 9px";
      aJson.style.fontSize = "11.5px";
      aJson.style.textDecoration = "none";
      aJson.href = ds.download_bundle_url;
      aJson.textContent = "↓ SI Bundle (.json)";
      links.appendChild(aJson);

      row.appendChild(links);
      box.appendChild(row);
    });
  }

  async function refreshDatasets() {
    try {
      const data = await station.api("/dataset/list");
      renderDatasetList(data.datasets || []);
    } catch (_) {}
  }

  function stopWebcamDemoStream() {
    if (camDemoTimer) { clearInterval(camDemoTimer); camDemoTimer = null; }
    if (camDemoStream) {
      camDemoStream.getTracks().forEach((t) => t.stop());
      camDemoStream = null;
    }
    camDemoBusy = false;
    if ($("btnV10CamDemoStart")) $("btnV10CamDemoStart").classList.remove("hidden");
    if ($("btnV10CamDemoFinish")) $("btnV10CamDemoFinish").classList.add("hidden");
  }

  async function startWebcamDemo() {
    const statusEl = $("v10CamDemoStatus");
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      if (statusEl) statusEl.textContent = "Trình duyệt không hỗ trợ webcam (hãy mở bằng http://127.0.0.1:8000 hoặc dùng tải video).";
      return;
    }
    try {
      await station.api("/demo/webcam/start", { method: "POST", body: JSON.stringify({}) });
      camDemoStream = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 }, audio: false });
      const vid = $("v10Webcam");
      const box = $("v10WebcamBox");
      if (vid && box) {
        vid.srcObject = camDemoStream;
        await vid.play();
        box.classList.remove("hidden");
      }
      if ($("btnV10CamDemoStart")) $("btnV10CamDemoStart").classList.add("hidden");
      if ($("btnV10CamDemoFinish")) $("btnV10CamDemoFinish").classList.remove("hidden");
      if (statusEl) statusEl.textContent = "Đang ghi thao tác (tự che mặt tại chỗ · 0 lưu ảnh)... Nhúm sản phẩm rồi thả vào khay đích, xong bấm 'Dừng & Học kỹ năng'.";

      const snap = document.createElement("canvas");
      snap.width = 640;
      snap.height = 480;
      const ctx = snap.getContext("2d");
      camDemoTimer = setInterval(async () => {
        if (camDemoBusy || !vid || !vid.videoWidth) return;
        camDemoBusy = true;
        try {
          ctx.drawImage(vid, 0, 0, 640, 480);
          const blob = await new Promise((res) => snap.toBlob(res, "image/jpeg", 0.72));
          if (!blob) return;
          const r = await fetch("/api/v10/demo/webcam/frame", {
            method: "POST",
            headers: { "Content-Type": "image/jpeg" },
            body: blob,
          });
          if (r.ok) {
            const d = await r.json();
            if (statusEl) {
              statusEl.textContent = `Đã xử lý ${d.frames_processed} khung (${d.hand_frames_detected} khung thấy tay · che ${d.faces_blurred_total} mặt · ${d.pinched ? "ĐANG NHÚM" : "MỞ TAY"})`;
            }
          }
        } catch (_) {
        } finally {
          camDemoBusy = false;
        }
      }, 140);
    } catch (e) {
      stopWebcamDemoStream();
      if (statusEl) statusEl.textContent = "Không mở được webcam: " + e.message;
    }
  }

  async function finishWebcamDemo() {
    const statusEl = $("v10CamDemoStatus");
    stopWebcamDemoStream();
    if (statusEl) statusEl.textContent = "Đang trích xuất ý định thao tác & kiểm định 5 lượt trên MuJoCo...";
    try {
      const res = await station.api("/demo/webcam/finish", {
        method: "POST",
        body: JSON.stringify({
          auto_teach: true,
          instruction_vi: $("v10Instruction") ? $("v10Instruction").value.trim() : "",
        }),
      });
      if (statusEl) statusEl.textContent = res.message_vi || res.status;
      station.setMsg(res.message_vi || "Đã xử lý thao tác webcam.", res.status !== "extracted");
      station.refreshStatus();
    } catch (e) {
      if (statusEl) statusEl.textContent = "Lỗi: " + e.message;
      station.setMsg(e.message, true);
    }
  }

  function bindEnterprise() {
    // Clean single-screen workbench tabs & teach sub-tabs
    document.querySelectorAll("[data-v10-tab]").forEach((btn) => {
      btn.addEventListener("click", () => setWorkbenchTab(btn.dataset.v10Tab));
    });
    document.querySelectorAll("[data-teach-mode]").forEach((btn) => {
      btn.addEventListener("click", () => setTeachSubMode(btn.dataset.teachMode));
    });

    // Role mode switcher (Non-tech default)
    if ($("btnV10ModeNontech")) $("btnV10ModeNontech").addEventListener("click", () => setRoleMode(false));
    if ($("btnV10ModeEngineer")) $("btnV10ModeEngineer").addEventListener("click", () => setRoleMode(true));

    // Always-visible Hero E-STOP & Clear E-STOP
    if ($("btnV10HeroEstop")) {
      $("btnV10HeroEstop").addEventListener("click", async () => {
        try {
          await station.api("/disturb", { method: "POST", body: JSON.stringify({ kind: "e_stop" }) });
          station.setMsg("⛔ ĐÃ DỪNG KHẨN CẤP (E-STOP). Toàn bộ lệnh chuyển động đã khóa.", true);
          station.refreshStatus();
        } catch (e) { station.setMsg(e.message, true); }
      });
    }
    if ($("btnV10HeroClearEstop")) {
      $("btnV10HeroClearEstop").addEventListener("click", async () => {
        try {
          await station.api("/disturb", { method: "POST", body: JSON.stringify({ kind: "clear_estop" }) });
          station.setMsg("Đã xóa E-STOP — trạm sẵn sàng nhận lệnh trở lại.", false);
          station.refreshStatus();
        } catch (e) { station.setMsg(e.message, true); }
      });
    }

    // Step 1: Switch Line Profile (auto-switch on select change + button) & Manage Custom SKUs
    async function switchActiveProfile() {
      const pid = $("v10LineProfileSelect") ? $("v10LineProfileSelect").value : "vnpt_equipment";
      try {
        if ($("btnV10SwitchProfile")) $("btnV10SwitchProfile").disabled = true;
        station.setMsg("Đang chuyển dây chuyền...", false);
        const res = await station.api("/skus/profile", { method: "POST", body: JSON.stringify({ profile_id: pid }) });
        station.setMsg(`Đang dùng: ${(res.active_profile && res.active_profile.name_vi) || pid}`, false);
        await refreshSkus();
        station.refreshStatus();
      } catch (e) {
        station.setMsg(e.message, true);
      } finally {
        if ($("btnV10SwitchProfile")) $("btnV10SwitchProfile").disabled = false;
      }
    }
    if ($("btnV10SwitchProfile")) $("btnV10SwitchProfile").addEventListener("click", switchActiveProfile);
    if ($("v10LineProfileSelect")) $("v10LineProfileSelect").addEventListener("change", switchActiveProfile);

    if ($("btnV10ToggleSkuForm")) {
      $("btnV10ToggleSkuForm").addEventListener("click", () => {
        if ($("v10SkuFormBox")) $("v10SkuFormBox").classList.toggle("hidden");
      });
    }

    if ($("btnV10SaveSku")) {
      $("btnV10SaveSku").addEventListener("click", async () => {
        const msg = $("v10SkuMsg");
        try {
          $("btnV10SaveSku").disabled = true;
          const label = $("v10SkuLabel").value.trim();
          const aliases = ($("v10SkuAliases").value || "").split(",").map((s) => s.trim()).filter(Boolean);
          const body = {
            label_vi: label,
            voice_aliases: aliases,
            shape: $("v10SkuShape").value,
            color_slot: $("v10SkuColor").value,
            length_mm: Number($("v10SkuLen").value || 56),
            width_mm: Number($("v10SkuWid").value || 42),
            height_mm: Number($("v10SkuHei").value || 28),
            mass_g: Number($("v10SkuMass").value || 75),
            force_limit_n: Number($("v10SkuForce").value || 24),
          };
          const res = await station.api("/skus/item", { method: "POST", body: JSON.stringify(body) });
          if (msg) {
            msg.textContent = `Đã thêm SKU '${res.sku.label_vi}' (${res.sku.sku_id}) vào dây chuyền!`;
            msg.style.color = "#34d399";
          }
          $("v10SkuLabel").value = "";
          $("v10SkuAliases").value = "";
          await refreshSkus();
          station.refreshStatus();
        } catch (e) {
          if (msg) {
            msg.textContent = e.message;
            msg.style.color = "#f87171";
          }
        } finally {
          $("btnV10SaveSku").disabled = false;
        }
      });
    }

    // Step 2: Human Webcam Demo & Short Video Upload
    if ($("btnV10CamDemoStart")) $("btnV10CamDemoStart").addEventListener("click", startWebcamDemo);
    if ($("btnV10CamDemoFinish")) $("btnV10CamDemoFinish").addEventListener("click", finishWebcamDemo);

    if ($("btnV10VideoDemoUpload")) {
      $("btnV10VideoDemoUpload").addEventListener("click", async () => {
        const fileIn = $("v10VideoDemoFile");
        const msg = $("v10VideoDemoMsg");
        const file = fileIn && fileIn.files && fileIn.files[0];
        if (!file) {
          if (msg) { msg.textContent = "Hãy chọn tệp video (.mp4 / .webm) trước."; msg.style.color = "#fbbf24"; }
          return;
        }
        try {
          $("btnV10VideoDemoUpload").disabled = true;
          if (msg) { msg.textContent = "Đang làm mờ mặt tại chỗ, trích xuất nhúm–thả & kiểm định MuJoCo..."; msg.style.color = "#93c5fd"; }
          const fd = new FormData();
          fd.append("file", file);
          fd.append("auto_teach", "true");
          fd.append("instruction_vi", $("v10Instruction") ? $("v10Instruction").value.trim() : "");
          const r = await fetch("/api/v10/demo/upload_video", { method: "POST", body: fd });
          const d = await r.json().catch(() => ({}));
          if (!r.ok) throw new Error(d.detail || `HTTP ${r.status}`);
          if (msg) {
            msg.textContent = d.message_vi || d.status;
            msg.style.color = d.status === "extracted" ? "#34d399" : "#fbbf24";
          }
          station.setMsg(d.message_vi || "Đã xử lý video.", d.status !== "extracted");
          station.refreshStatus();
        } catch (e) {
          if (msg) { msg.textContent = e.message; msg.style.color = "#f87171"; }
        } finally {
          $("btnV10VideoDemoUpload").disabled = false;
        }
      });
    }

    // Step 4: Safe Synthetic Data Factory (LeRobot v2.1 + SI Deploy Bundle)
    if ($("btnV10DsGenerate")) {
      $("btnV10DsGenerate").addEventListener("click", async () => {
        const statusEl = $("v10DsStatus");
        const metricsEl = $("v10DsMetrics");
        try {
          $("btnV10DsGenerate").disabled = true;
          if (statusEl) {
            statusEl.textContent = "Đang chạy nhân bản đa nhiễu, lọc an toàn lực & đóng gói LeRobot v2.1 (.zip)...";
            statusEl.style.color = "#93c5fd";
          }
          const res = await station.api("/dataset/generate", {
            method: "POST",
            body: JSON.stringify({
              obj_id: $("v10DsObjSelect") ? $("v10DsObjSelect").value : null,
              tray_id: $("v10DsTraySelect") ? $("v10DsTraySelect").value : "tray_red",
              n_episodes: Number($("v10DsEpisodes") ? $("v10DsEpisodes").value : 10),
              tier_mix: $("v10DsTier") ? $("v10DsTier").value : "T1_moderate",
              include_video: $("v10DsIncludeVideo") ? $("v10DsIncludeVideo").checked : true,
              instruction_vi: $("v10Instruction") ? $("v10Instruction").value.trim() : "",
            }),
          });
          if (metricsEl) {
            metricsEl.textContent = `Time-to-Dataset: ${res.time_to_dataset_sec}s · ${res.passed_episodes}/${res.attempted_episodes} sạch (${res.throughput_eps_per_min} ep/phút)`;
          }
          if (statusEl) {
            statusEl.textContent = res.comparison_note_vi || `Hoàn tất xuất ${res.dataset_id}.`;
            statusEl.style.color = "#34d399";
          }
          station.setMsg(`Đã xuất gói LeRobot v2.1 (${res.passed_episodes} ep sạch, ${res.zip_size_kb} KB) trong ${res.time_to_dataset_sec}s.`, false);
          await refreshDatasets();
        } catch (e) {
          if (statusEl) { statusEl.textContent = "Lỗi sinh dữ liệu: " + e.message; statusEl.style.color = "#f87171"; }
          station.setMsg(e.message, true);
        } finally {
          $("btnV10DsGenerate").disabled = false;
        }
      });
    }

    setRoleMode(false);
    refreshSkus();
    refreshDatasets();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bindEnterprise);
  } else {
    bindEnterprise();
  }
})();
