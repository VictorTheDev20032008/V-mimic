# Blockers Log

| ID | Description | Status | Resolution / Mitigation |
|---|---|---|---|
| B-01 | No NVIDIA CUDA GPU on host machine (Intel Iris Xe integrated graphics, CPU-only) | MITIGATED | Using CPU-only PyTorch (`2.14.1+cpu`) + lightweight 26-D object-centric ACT-mini (`190,373` params, trains in `16.45s`, infers in `6.55 ms`). ResNet-18/Diffusion vision backbones deferred to GPU/Colab. |
| B-02 | No live VNPT AI API credentials (`VNPT_API_KEY`, `VNPT_API_BASE_URL`) present in workspace | EXPECTED / MITIGATED | Never make unauthorized calls. Adapter explicitly labels `LOCAL_HEURISTIC` vs `MOCK_CONTRACT` vs `LIVE_VNPT`. Full HTTP 200/500 contract tested locally via `httpx.MockTransport`. |
| B-03 | `UPPAAL` binary (`verifyta`) not installed locally on Windows | MITIGATED | Implemented exact exhaustive BFS/CTL discrete model checker in Python (`src/vmimic_v10/formal_verifier.py`: 115 states, 348 transitions, P1–P6 verified) AND exported syntactically valid UPPAAL `.xml`/`.q` artifacts for external `verifyta` verification. |
| B-04 | Real physical robot hardware & real VNPT transaction-center camera stream not available | OUT OF SCOPE / DISCLOSED | Clearly labeled as MuJoCo simulation prototype; sim-to-real limitations explicitly documented in `FINAL_REPORT.md`. |
