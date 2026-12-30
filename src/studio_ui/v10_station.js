/* V-Mimic v10.1 — Interactive VNPT Internet Equipment Preparation Station UI */
(function () {
  const $ = (id) => document.getElementById(id);

  async function api(path, opts) {
    const r = await fetch(`/api/v10${path}`, {
      headers: { "Content-Type": "application/json" },
      ...(opts || {}),
    });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error((typeof d.detail === "object" ? JSON.stringify(d.detail) : d.detail) || `HTTP ${r.status}`);
    return d;
  }

  function setMsg(text, isErr) {
    const el = $("v10StatusMsg");
    if (!el) return;
    el.textContent = text;
    el.style.color = isErr ? "#f87171" : "#34d399";
  }

  async function refreshFrame() {
    const img = $("v10LiveImg");
    if (!img) return;
    const base = img.dataset.src || "/api/v10/frame.jpg";
    img.src = `${base}?t=${Date.now()}`;
  }

  // The server draws a new frame every two control steps while the robot runs; show them as they come.
  async function withLiveView(job) {
    let running = true;
    (async () => {
      while (running) {
        const img = $("v10LiveImg");
        const next = new Image();
        next.src = `/api/v10/frame.jpg?t=${Date.now()}`;
        await next.decode().catch(() => {});
        if (running && img && next.naturalWidth) img.src = next.src;
        await new Promise((done) => setTimeout(done, 80));
      }
    })();
    try { return await job(); } finally { running = false; }
  }

  async function refreshStatus() {
    if (!$("view-v10") || !$("view-v10").classList.contains("active")) return;
    const liveImg = $("v10LiveImg");
    if (liveImg && !liveImg.getAttribute("src")) refreshFrame();
    try {
      const s = await api("/status");
      const lastCall = s.last_vnpt_call || {};
      const vnptMode = lastCall.execution_mode || (s.vnpt_ai && s.vnpt_ai.execution_mode) || "LOCAL_HEURISTIC";
      const fbTag = lastCall.fallback_triggered ? " (FALLBACK)" : "";
      const badge = $("v10VnptBadge");
      if (badge) {
        badge.textContent = (vnptMode === "LIVE_VNPT" ? "VNPT AI · LIVE" : vnptMode === "MOCK_CONTRACT" ? "VNPT AI · MOCK" : "VNPT AI · LOCAL") + fbTag;
        badge.className = vnptMode === "LIVE_VNPT" && !lastCall.fallback_triggered ? "status-pill pill-emerald" : "status-pill pill-blue";
      }
      const fBadge = $("v10FormalBadge");
      if (fBadge) {
        fBadge.textContent = s.formal_verified
          ? (s.uppaal_cli_verified ? "UPPAAL verifyta: PASS" : "Trạng thái BFS: 325/325 (chưa chạy verifyta)")
          : "Kiểm tra trạng thái: LỖI";
      }
      const pBadge = $("v10PercepBadge");
      if (pBadge) {
        const ov = s.perception_overlay || {};
        const fm = s.frame_meta || {};
        const conf = ov.mean_confidence ? ` (${Math.round(ov.mean_confidence * 100)}%)` : "";
        const staleTag = fm.stale ? " [STALE]" : fm.seq ? ` #${fm.seq}` : "";
        pBadge.textContent = (s.observation_mode === "RGB_CAMERA_PERCEPTION" ? `Camera RGB-D mô phỏng${conf}` : "Sim Ground Truth") + staleTag;
      }
      const isoBadge = $("v10IsoBadge");
      if (isoBadge) {
        try {
          const iso = await api("/compliance/iso10218");
          const pfl = (iso.pillars && iso.pillars.pfl) || {};
          const ssm = (iso.pillars && iso.pillars.ssm) || {};
          const tag = iso.overall_status === "SIM_AUDIT_ESTOP_ACTIVE" ? "E-STOP" : (iso.overall_status === "SIM_AUDIT_PASS" ? "OK" : "CHECK");
          isoBadge.textContent = `An toàn mô phỏng (${tag}) · PFL ${pfl.fragile_force_limit_n ?? 22}N · E-Stop ${ssm.commands_after_estop ?? 0} lệnh · L91/2025`;
          isoBadge.className = iso.overall_status === "SIM_AUDIT_PASS" ? "status-pill pill-emerald" : "status-pill pill-blue";
        } catch (_) {}
      }
      const vBox = $("v10VaultSummary");
      if (vBox) {
        const vc = s.vault_counts || {};
        const ms = s.memory_stats || {};
        vBox.innerHTML = `Vault: <strong>${vc.verified || 0} VERIFIED</strong> · ${vc.experimental || 0} EXP · ${vc.rejected || 0} REJECTED · ${vc.quarantined_files || 0} Quarantined | Failure Memory: <strong>${ms.total_records || 0}</strong> events (${ms.overall_recovery_rate_pct || 0}% recovered)`;
      }
      const qBox = $("v10ClarifyBox");
      if (qBox) {
        const pend = s.clarification_pending && s.clarification_pending.needs_clarification ? s.clarification_pending : null;
        qBox.classList.toggle("hidden", !pend);
        $("v10ClarifyQuestion").textContent = pend ? (pend.question_vi || "") : "";
        $("v10ConfirmRow").classList.toggle("hidden", !(pend && pend.confirm_rule));
      }
      if (s.last_trace && $("v10TraceBox")) {
        const t = s.last_trace;
        const stratLabel = t.strategy_fallback_reason ? `${t.executed_strategy || t.strategy} (fallback from ${t.requested_strategy}: ${t.strategy_fallback_reason})` : (t.executed_strategy || t.strategy);
        const lines = [
          `Verdict: ${t.passed ? "PASS" : (t.abstention ? "ABSTAIN" : "STOP")} (${t.final_mode}) | Strategy: ${stratLabel} | Obs: ${t.observation_mode}`,
          `Channel: ${t.execution_channel || "DIRECT"} | ACT Loaded: ${t.act_model_loaded ? "YES" : "NO"} | Retries: ${t.retries_used} | Failures: ${(t.failures_detected || []).join(", ") || "none"}`,
          `Safety: ${t.safety_violations} violations, ${t.safety_interventions} interventions | Peak Force: ${t.peak_force_n} N (transient: ${t.peak_transient_force_n ?? t.peak_force_n} N)`,
          `Inference: ${(t.mean_inference_ms || 0).toFixed(2)} ms | Perception Err: ${t.perception_err_mm ?? "n/a"} mm | Tray: ${t.target_tray_used || "none (no substitution)"}`,
          ...(t.timeline || []).slice(-10).map((e) => `  [t=${e.step}] ${e.mode}: ${e.msg}`),
        ];
        $("v10TraceBox").textContent = lines.join("\n");
      }
      refreshFrame();
    } catch (e) {
      setMsg("Status error: " + e.message, true);
    }
  }

  // Used by v10_talk.js and v10_enterprise.js.
  const station = (window.V10Station = { api, withLiveView, refreshStatus, refreshFrame, setMsg });

  async function bind() {
    document.querySelectorAll(".nav-tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (btn.dataset.view === "v10") {
          setTimeout(refreshStatus, 80);
        }
      });
    });

    if ($("btnV10Reset")) {
      $("btnV10Reset").addEventListener("click", async () => {
        try {
          setMsg("Đang reset trạm VNPT...", false);
          await api("/reset", {
            method: "POST",
            body: JSON.stringify({
              scenario: $("v10Scenario").value,
              embodiment: $("v10Embodiment").value,
              observation_mode: $("v10ObsMode").value,
              seed: Number($("v10Seed").value || 3001),
            }),
          });
          setMsg("Đã reset trạm thiết bị Internet VNPT.", false);
          refreshStatus();
        } catch (e) { setMsg(e.message, true); }
      });
    }

    if ($("btnV10Teach")) {
      $("btnV10Teach").addEventListener("click", async () => {
        try {
          $("btnV10Teach").disabled = true;
          setMsg("Đang tạo thao tác mẫu mô phỏng, trích xuất Object-Centric Skill, huấn luyện ACT-mini (CPU) & kiểm định...", false);
          const res = await api("/demonstrate", {
            method: "POST",
            body: JSON.stringify({
              obj_id: $("v10ObjSelect").value,
              tray_id: $("v10TraySelect").value,
              instruction_vi: $("v10Instruction").value.trim(),
              train_act_mini: $("v10TrainAct").checked,
              epochs: 16,
            }),
          });
          const val = res.validation || {};
          const actStr = res.act_mini ? ` | ACT-mini val_loss=${res.act_mini.best_val_loss} (${res.act_mini.train_time_sec}s)` : "";
          setMsg(`Đã học skill '${res.skill_id}' -> ${res.vault_state} (${val.n_passed}/${val.n_trials} PASS)${actStr}`, false);
          refreshStatus();
        } catch (e) { setMsg(e.message, true); }
        finally { $("btnV10Teach").disabled = false; }
      });
    }

    if ($("btnV10Execute")) {
      $("btnV10Execute").addEventListener("click", async () => {
        try {
          $("btnV10Execute").disabled = true;
          setMsg("Đang thực thi vòng kín Observe → Plan → Execute → Verify → Recover...", false);
          const tr = await withLiveView(() => api("/execute", {
            method: "POST",
            body: JSON.stringify({
              strategy: $("v10Strategy").value,
              observation_mode: $("v10ObsMode").value,
              enable_recovery: $("v10EnableRec").checked,
              enable_clarification: $("v10EnableClar").checked,
              memory_mode: "retrieved",
            }),
          }));
          setMsg(`Hoàn tất: ${tr.passed ? "PASS" : tr.final_mode} (retries=${tr.retries_used}, force=${tr.peak_force_n}N)`, !tr.passed);
          refreshStatus();
        } catch (e) { setMsg(e.message, true); }
        finally { $("btnV10Execute").disabled = false; }
      });
    }

    if ($("btnV10ClarifySend")) {
      const clarifyBtns = ["btnV10ClarifySend", "btnV10UseStated", "btnV10KeepTaught"].map($);
      const sendRule = async (body) => {
        try {
          clarifyBtns.forEach((b) => { b.disabled = true; });
          setMsg("Đang xử lý quy tắc...", false);
          const res = await api("/clarify", { method: "POST", body: JSON.stringify(body) });
          if (res.status === "clarified") {
            const failed = res.revalidated && res.vault_state !== "VERIFIED";
            setMsg(`Đã hiểu quy tắc: ${res.rule_label_vi}${res.revalidated ? ` · kiểm định lại: ${res.vault_state}` : ""}`, failed);
          } else if (res.status === "kept_taught_rule") {
            setMsg("Giữ nguyên bài đã dạy.", false);
          } else {
            setMsg(res.question_vi || "Quy tắc còn mâu thuẫn. Vui lòng chọn rõ một khay.", true);
          }
          if (res.status !== "not_understood") $("v10ClarifyInput").value = "";
          refreshStatus();
        } catch (e) { setMsg(e.message, true); }
        finally { clarifyBtns.forEach((b) => { b.disabled = false; }); }
      };
      station.sendRule = sendRule;
      $("btnV10ClarifySend").addEventListener("click", () => sendRule({ answer_vi: $("v10ClarifyInput").value.trim() }));
      $("btnV10UseStated").addEventListener("click", () => sendRule({ confirm: true }));
      $("btnV10KeepTaught").addEventListener("click", () => sendRule({ confirm: false }));
    }

    document.querySelectorAll(".v10-dist-btn").forEach((b) => {
      b.addEventListener("click", async () => {
        try {
          const kind = b.dataset.dist;
          const mid = $("v10MidSched") && $("v10MidSched").checked && ["move_object", "drop_object", "place_obstacle", "swap_trays"].includes(kind);
          const out = await api("/disturb", {
            method: "POST",
            body: JSON.stringify({ kind, obj_id: $("v10ObjSelect").value, schedule_mid_execution: mid }),
          });
          setMsg(mid ? `Đã đặt nhiễu giữa chừng: ${kind}` : `Đã kích hoạt nhiễu: ${kind} (${JSON.stringify(out)})`, false);
          refreshFrame();
        } catch (e) { setMsg(e.message, true); }
      });
    });

    if ($("btnV10LoadBench")) {
      $("btnV10LoadBench").addEventListener("click", async () => {
        try {
          const b = await api("/benchmarks");
          $("v10BenchPre").textContent = JSON.stringify(b, null, 2);
          $("v10BenchPre").classList.remove("hidden");
        } catch (e) { setMsg(e.message, true); }
      });
    }

    // Load live station state immediately if v10 is the default landing view
    if ($("view-v10") && $("view-v10").classList.contains("active")) {
      setTimeout(refreshStatus, 60);
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bind);
  } else {
    bind();
  }
})();
