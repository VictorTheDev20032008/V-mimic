/* V-Mimic v10.0 — Interactive VNPT Internet Equipment Preparation Station UI */
(function () {
  const $ = (id) => document.getElementById(id);

  function esc(s) {
    return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  async function api(path, opts) {
    const r = await fetch(`/api/v10${path}`, {
      headers: { "Content-Type": "application/json" },
      ...(opts || {}),
    });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(d.detail || `HTTP ${r.status}`);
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
    if (img) img.src = `/api/v10/frame.jpg?t=${Date.now()}`;
  }

  async function refreshStatus() {
    if (!$("view-v10") || !$("view-v10").classList.contains("active")) return;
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
        fBadge.textContent = s.formal_verified ? (s.uppaal_cli_verified ? "Formal: VERIFIED (UPPAAL)" : "Formal: Abstract PASS (no verifyta)") : "Formal Verifier: FAIL";
      }
      const pBadge = $("v10PercepBadge");
      if (pBadge) {
        const ov = s.perception_overlay || {};
        const fm = s.frame_meta || {};
        const conf = ov.mean_confidence ? ` (${Math.round(ov.mean_confidence * 100)}%)` : "";
        const staleTag = fm.stale ? " [STALE]" : fm.seq ? ` #${fm.seq}` : "";
        pBadge.textContent = (s.observation_mode === "RGB_CAMERA_PERCEPTION" ? `RGB-D Camera${conf}` : "Sim Ground Truth") + staleTag;
      }
      const vBox = $("v10VaultSummary");
      if (vBox) {
        const vc = s.vault_counts || {};
        const ms = s.memory_stats || {};
        vBox.innerHTML = `Vault: <strong>${vc.verified || 0} VERIFIED</strong> · ${vc.experimental || 0} EXP · ${vc.rejected || 0} REJECTED · ${vc.quarantined_files || 0} Quarantined | Failure Memory: <strong>${ms.total_records || 0}</strong> events (${ms.overall_recovery_rate_pct || 0}% recovered)`;
      }
      const qBox = $("v10ClarifyBox");
      if (qBox) {
        if (s.clarification_pending && s.clarification_pending.needs_clarification) {
          qBox.classList.remove("hidden");
          $("v10ClarifyQuestion").textContent = s.clarification_pending.question_vi || "";
        } else {
          qBox.classList.add("hidden");
        }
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
          setMsg("Đang quay demo, trích xuất Object-Centric Skill, huấn luyện ACT-mini (CPU) & kiểm định...", false);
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
          const tr = await api("/execute", {
            method: "POST",
            body: JSON.stringify({
              strategy: $("v10Strategy").value,
              observation_mode: $("v10ObsMode").value,
              enable_recovery: $("v10EnableRec").checked,
              enable_clarification: $("v10EnableClar").checked,
              memory_mode: "retrieved",
            }),
          });
          setMsg(`Hoàn tất: ${tr.passed ? "PASS" : tr.final_mode} (retries=${tr.retries_used}, force=${tr.peak_force_n}N)`, !tr.passed);
          refreshStatus();
        } catch (e) { setMsg(e.message, true); }
        finally { $("btnV10Execute").disabled = false; }
      });
    }

    if ($("btnV10ClarifySend")) {
      $("btnV10ClarifySend").addEventListener("click", async () => {
        try {
          const ans = $("v10ClarifyInput").value.trim();
          const res = await api("/clarify", { method: "POST", body: JSON.stringify({ answer_vi: ans }) });
          setMsg(`Đã cập nhật quy tắc: ${res.resolved_hypothesis || "updated"}`, false);
          $("v10ClarifyInput").value = "";
          refreshStatus();
        } catch (e) { setMsg(e.message, true); }
      });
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
          setMsg(mid ? `Đã đặt nhiễu giữa chừng: ${kind}` : `Đã kích hoạt nhiễu: ${esc(kind)} (${esc(JSON.stringify(out))})`, false);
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
  }

  document.addEventListener("DOMContentLoaded", bind);
  if (document.readyState !== "loading") bind();
})();
