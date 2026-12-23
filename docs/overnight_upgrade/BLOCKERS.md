# Blockers Log

| ID | Description | Status | Resolution / Mitigation |
|---|---|---|---|
| B-01 | No NVIDIA CUDA GPU on host machine (Intel Iris Xe integrated graphics, CPU-only) | MITIGATED | Using CPU-only PyTorch + lightweight 26-D object-centric ACT-mini (~140K params) and fast headless MuJoCo physics. ResNet-18/Diffusion vision backbones deferred to GPU/Colab. |
| B-02 | No live VNPT AI API credentials (`VNPT_API_KEY`, `VNPT_API_BASE_URL`) present in workspace | EXPECTED / MITIGATED | Never make unauthorized calls. Adapter explicitly labels `LOCAL_HEURISTIC` vs `MOCK_CONTRACT` vs `LIVE_VNPT`. Full HTTP contract tested locally via `httpx.MockTransport`. |
| B-03 | `UPPAAL` binary (`verifyta`) not installed locally on Windows | MITIGATED | Implemented exact exhaustive BFS/CTL discrete model checker in Python (`src/vmimic_v10/formal_verifier.py`) AND exported syntactically valid UPPAAL `.xml`/`.q` artifacts for external verification. |
