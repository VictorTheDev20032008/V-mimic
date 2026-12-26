"""
Parcel Sorting — nguồn sự thật duy nhất cho mọi tham số có thể chỉnh sửa.
--------------------------------------------------------------------------
Sửa giá trị trong tệp này rồi khởi động lại server là có hiệu lực. Không cần đụng logic lõi.
Hướng dẫn từng mục: docs/parcel_sorting/EDITABLE_CONFIG_GUIDE.md

Quy ước:
  - Đơn vị: mét, kilogram, Newton, giây; góc ghi rõ `_deg`.
  - Gốc toạ độ z = 0 là MẶT BÀN; đế robot ở (0, 0); +x hướng ra phía người xem, +y sang phải.
  - `validate_config()` chạy khi nạp module và báo lỗi tiếng Việt nếu giá trị không dùng được.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
OUTPUT_DIR = ROOT_DIR / "outputs"
ASSET_DIR = OUTPUT_DIR / "parcel_assets"
VAULT_DIR = OUTPUT_DIR / "parcel_vault"
BENCHMARK_DIR = OUTPUT_DIR / "parcel_benchmarks"

RGB = tuple[int, int, int]


# =============================================================================
# 1. KIỆN HÀNG (K1..K6)
# =============================================================================


@dataclass(frozen=True)
class ParcelSpec:
    id: str
    name_vi: str
    badge: str  # DỄ VỠ | HỎA TỐC | NẶNG | CHUẨN (chỉ là nhãn in trên kiện, không phải luật)
    color: RGB
    size_m: tuple[float, float, float]  # (rộng = cạnh gripper kẹp, dài, cao)
    mass_kg: float
    fragile: bool
    crush_force_n: float  # lực tiếp xúc tối đa kiện chịu được
    start_xy: tuple[float, float]
    start_yaw_deg: float
    tracking_code: str
    fallback_bin: str  # CHỈ bộ luật dự phòng offline dùng khi nghe "phân loại tất cả"; LLM không bị ràng buộc
    note_vi: str = ""


PARCELS: tuple[ParcelSpec, ...] = (
    ParcelSpec("K1", "Ly thủy tinh", "DỄ VỠ", (92, 158, 224), (0.056, 0.078, 0.064), 0.18, True, 18.0,
               (0.55, -0.14), 0.0, "VN-2612-0001", "bin_A"),
    ParcelSpec("K2", "Hồ sơ hợp đồng", "HỎA TỐC", (232, 138, 74), (0.062, 0.124, 0.030), 0.12, False, 40.0,
               (0.40, -0.012), 0.0, "VN-2612-0002", "bin_B"),
    ParcelSpec("K3", "Modem Wi-Fi", "CHUẨN", (201, 164, 118), (0.066, 0.104, 0.062), 0.34, False, 45.0,
               (0.55, 0.0), 0.0, "VN-2612-0003", "bin_B"),
    ParcelSpec("K4", "Bộ phụ tùng máy", "NẶNG", (158, 118, 78), (0.070, 0.126, 0.088), 0.85, False, 60.0,
               (0.40, 0.165), 0.0, "VN-2612-0004", "bin_C"),
    ParcelSpec("K5", "Sim kit", "HỎA TỐC", (110, 190, 138), (0.050, 0.078, 0.044), 0.10, False, 40.0,
               (0.40, -0.14), 0.0, "VN-2612-0005", "bin_B"),
    ParcelSpec("K6", "Cáp quang cuộn", "CHUẨN", (178, 150, 206), (0.060, 0.092, 0.054), 0.26, False, 45.0,
               (0.55, 0.14), 0.0, "VN-2612-0006", "bin_reject", "Tem vận đơn bị nhòe, cần kiểm tra lại"),
)


# =============================================================================
# 2. KHAY ĐÍCH
# =============================================================================


@dataclass(frozen=True)
class BinSpec:
    id: str
    label_vi: str
    sublabel_vi: str
    color: RGB
    inner_size_m: tuple[float, float]  # (theo x, theo y)
    wall_height_m: float
    wall_thickness_m: float
    center_xy: tuple[float, float]
    aliases_vi: tuple[str, ...] = ()
    soft_floor: bool = False
    hazard_rim: bool = False


BINS: tuple[BinSpec, ...] = (
    BinSpec("bin_A", "KHAY A", "DỄ VỠ", (56, 132, 224), (0.170, 0.250), 0.056, 0.006, (0.530, -0.385),
            ("khay a", "khay dễ vỡ", "khay xanh"), soft_floor=True),
    BinSpec("bin_B", "KHAY B", "CHUẨN", (150, 160, 174), (0.170, 0.250), 0.056, 0.006, (0.300, -0.385),
            ("khay b", "khay chuẩn", "khay xám", "khay bạc")),
    BinSpec("bin_C", "KHAY C", "NẶNG / LỚN", (232, 160, 36), (0.170, 0.250), 0.056, 0.009, (0.530, 0.385),
            ("khay c", "khay nặng", "khay lớn", "khay vàng")),
    BinSpec("bin_reject", "KHAY LOẠI", "CẦN KIỂM TRA", (232, 92, 82), (0.170, 0.250), 0.056, 0.006, (0.300, 0.385),
            ("khay loại", "khay lỗi", "khay reject", "khay đỏ"), hazard_rim=True),
)


# =============================================================================
# 3. BẢN ĐỒ, ÁNH SÁNG, CAMERA
# =============================================================================


@dataclass(frozen=True)
class CameraSpec:
    id: str
    label_vi: str
    pos: tuple[float, float, float]
    look_at: tuple[float, float, float]
    fovy_deg: float


CAMERAS: tuple[CameraSpec, ...] = (
    CameraSpec("three_quarter", "Toàn cảnh 3/4", (1.62, -0.80, 1.00), (0.24, 0.02, 0.20), 40.0),
    CameraSpec("overhead", "Từ trên xuống", (0.40, 0.0, 1.62), (0.40, 0.0, 0.0), 44.0),
    CameraSpec("side_check", "Ngang · kiểm tra độ cao thả", (0.40, -1.75, 0.46), (0.38, 0.0, 0.20), 37.0),
)
WRIST_CAMERA_ID = "wrist_cam"
WRIST_CAMERA_LABEL_VI = "Camera cổ tay"
WRIST_CAMERA_FOVY_DEG = 72.0
DEFAULT_CAMERA = "three_quarter"


@dataclass(frozen=True)
class SceneLook:
    table_x: tuple[float, float] = (-0.32, 0.82)
    table_y: tuple[float, float] = (-0.66, 0.66)
    table_height_m: float = 0.76
    table_color: RGB = (150, 156, 166)
    frame_color: RGB = (28, 30, 36)
    floor_color: RGB = (34, 40, 50)
    floor_grid_color: RGB = (52, 60, 74)
    sky_top: RGB = (16, 20, 30)
    sky_bottom: RGB = (58, 68, 86)
    pick_mat_center_xy: tuple[float, float] = (0.475, 0.0)
    pick_mat_size_m: tuple[float, float] = (0.35, 0.44)
    pick_mat_color: RGB = (44, 48, 56)
    human_zone_center_xy: tuple[float, float] = (0.815, 0.30)
    human_zone_radius_m: float = 0.165
    key_light: float = 0.58  # 0..1; đèn chính, có bóng đổ
    fill_light: float = 0.30
    rim_light: float = 0.24
    ambient_light: float = 0.24
    led_idle: RGB = (52, 211, 153)
    led_running: RGB = (251, 191, 36)
    led_alert: RGB = (248, 82, 82)


LOOK = SceneLook()
DEMO_OBSTACLE_XY = (0.515, 0.222)  # chỗ nút "Thêm vật cản" đặt cọc cam: giữa vùng gắp và KHAY C


@dataclass(frozen=True)
class StudioView:
    """Khung hình trực tiếp trên web."""

    width: int = 960
    height: int = 540
    fps: float = 20.0
    jpeg_quality: int = 82
    playback_speed: float = 1.6  # 1.0 = đúng thời gian thực; 0 = chạy nhanh nhất có thể
    stale_after_s: float = 3.0


VIEW = StudioView()


# =============================================================================
# 4. BIÊN VẬT LÝ (Physics Envelope) — nới rộng sẽ làm yếu lớp an toàn
# =============================================================================


@dataclass(frozen=True)
class EnvelopeLimits:
    ws_min_m: tuple[float, float, float] = (0.24, -0.50, 0.010)
    ws_max_m: tuple[float, float, float] = (0.66, 0.50, 0.520)
    max_reach_xy_m: float = 0.72  # bán kính với tới tính từ đế robot, khi bàn kẹp chúi thẳng xuống
    max_speed_mps: float = 0.65
    max_accel_mps2: float = 3.50
    max_yaw_rate_dps: float = 150.0
    max_release_height_m: float = 0.060  # khoảng rơi tối đa cho mọi kiện; kiện nặng hoặc dễ vỡ bị siết thêm, xem max_drop_m()
    impact_n_per_kg_mps: float = 202.0  # đo trong mô hình: lực chạm đỉnh = 202 * khối lượng * vận tốc chạm (đáy khay cứng)
    approach_height_range_m: tuple[float, float] = (0.06, 0.24)  # đầu kẹp cao hơn đỉnh kiện
    max_grip_force_n: float = 20.0  # trần của gripper Panda trong mô hình robosuite
    crush_margin: float = 0.75  # lực kẹp <= 75% lực phá hủy của kiện
    robot_collision_limit_n: float = 45.0  # tay máy chạm khay/bàn/vật cản quá mức này = không an toàn
    human_pause_timeout_s: float = 90.0
    max_grasp_retries: int = 2
    max_agent_turns: int = 12


LIMITS = EnvelopeLimits()

# Chế độ kẹp và tốc độ mà LLM được chọn (giá trị vẫn bị LIMITS chặn trần).
GRIP_FORCE_N: dict[str, float] = {"gentle": 8.0, "standard": 13.0, "firm": 20.0}
SPEED_MPS: dict[str, float] = {"slow": 0.18, "normal": 0.38, "fast": 0.60}


# =============================================================================
# 5. KHO KINH NGHIỆM (Experience Vault)
# =============================================================================


@dataclass(frozen=True)
class VaultPolicy:
    min_trials: int = 5
    pass_rate_threshold: float = 0.80
    validation_seeds: tuple[int, ...] = (7101, 7102, 7103, 7104, 7105, 7106)


VAULT = VaultPolicy()


# =============================================================================
# 6. BỘ NÃO LLM (khoá bí mật và tên model đọc từ .env)
# =============================================================================

PROVIDERS = ("auto", "vnpt", "local", "gemini", "rule")
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_LOCAL_MODEL = "qwen2.5:7b-instruct"


@dataclass(frozen=True)
class LLMTuning:
    request_timeout_s: float = 45.0
    provider_cooldown_s: float = 60.0  # sau khi lỗi, nghỉ bấy lâu mới thử lại
    overloaded_retry_s: float = 2.0  # gặp 503 thì chờ bấy lâu rồi thử lại đúng một lần
    gemini_thinking_level: str | None = "low"  # "low" | "medium" | "high"; None = mặc định của model (chậm hơn). Dòng gemini-2.x bỏ qua mục này
    max_invalid_replies: int = 2  # số lần liên tiếp LLM trả tool-call hỏng trước khi chuyển dự phòng


LLM = LLMTuning()


@dataclass(frozen=True)
class LLMSettings:
    """Cấu hình LLM đọc từ .env. Tệp chỉ được nạp một lần, nên sửa .env xong phải khởi động lại server. `repr` không bao giờ in khoá."""

    provider: str
    gemini_model: str
    local_base_url: str
    local_model: str
    gemini_api_key: str = field(repr=False, default="")


def load_llm_settings() -> LLMSettings:
    from dotenv import load_dotenv

    load_dotenv(ROOT_DIR / ".env", override=False)
    provider = os.getenv("PARCEL_LLM_PROVIDER", "").strip().lower() or "auto"
    if provider not in PROVIDERS:
        raise ValueError(f"PARCEL_LLM_PROVIDER phải là một trong {PROVIDERS}")
    return LLMSettings(
        provider=provider,
        gemini_model=os.getenv("GEMINI_MODEL", "").strip() or DEFAULT_GEMINI_MODEL,
        local_base_url=os.getenv("LOCAL_LLM_BASE_URL", "").strip().rstrip("/"),
        local_model=os.getenv("LOCAL_LLM_MODEL", "").strip() or DEFAULT_LOCAL_MODEL,
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
    )


# =============================================================================
# Tra cứu, kiểm tra hợp lệ, dấu vân tay cấu hình — không cần sửa phần dưới
# =============================================================================

PARCEL_BY_ID: dict[str, ParcelSpec] = {p.id: p for p in PARCELS}
BIN_BY_ID: dict[str, BinSpec] = {b.id: b for b in BINS}
CAMERA_IDS: tuple[str, ...] = tuple(c.id for c in CAMERAS) + (WRIST_CAMERA_ID,)

GRIPPER_MAX_OPENING_M = 0.080


def max_drop_m(parcel_id: str) -> float:
    """Độ cao thả lớn nhất mà lực chạm vẫn dưới `crush_margin` lực phá hủy của kiện."""
    p = PARCEL_BY_ID[parcel_id]
    impact_speed = LIMITS.crush_margin * p.crush_force_n / (LIMITS.impact_n_per_kg_mps * p.mass_kg)
    return min(LIMITS.max_release_height_m, impact_speed**2 / (2 * 9.81))


class ConfigError(ValueError):
    """Giá trị trong config.py không dùng được; thông điệp nói rõ chỗ cần sửa."""


def validate_config() -> None:
    def fail(msg: str) -> None:
        raise ConfigError(f"config.py: {msg}")

    if len(PARCEL_BY_ID) != len(PARCELS):
        fail("có hai kiện trùng mã id")
    if len(BIN_BY_ID) != len(BINS):
        fail("có hai khay trùng mã id")
    for p in PARCELS:
        if not 0.02 <= p.size_m[0] <= GRIPPER_MAX_OPENING_M - 0.008:
            fail(f"{p.id}: bề rộng kẹp {p.size_m[0]} m phải trong 0.020..{GRIPPER_MAX_OPENING_M - 0.008:.3f} m")
        if p.size_m[1] < p.size_m[0]:
            fail(f"{p.id}: chiều dài phải lớn hơn hoặc bằng chiều rộng")
        if min(p.size_m) <= 0 or p.mass_kg <= 0 or p.crush_force_n <= 0:
            fail(f"{p.id}: kích thước, khối lượng, lực phá hủy phải dương")
        if max_drop_m(p.id) < 0.002:
            fail(f"{p.id}: quá nặng so với lực chịu được, robot không thể đặt xuống an toàn")
        if p.fallback_bin not in BIN_BY_ID:
            fail(f"{p.id}: fallback_bin '{p.fallback_bin}' không tồn tại")
        if not (LIMITS.ws_min_m[0] <= p.start_xy[0] <= LIMITS.ws_max_m[0] and abs(p.start_xy[1]) <= LIMITS.ws_max_m[1]):
            fail(f"{p.id}: start_xy nằm ngoài vùng làm việc")
    for b in BINS:
        x, y = b.center_xy
        if not (LIMITS.ws_min_m[0] <= x <= LIMITS.ws_max_m[0] and LIMITS.ws_min_m[1] <= y <= LIMITS.ws_max_m[1]):
            fail(f"{b.id}: tâm khay nằm ngoài vùng làm việc")
    if LIMITS.max_grip_force_n > 20.0:
        fail("max_grip_force_n không được vượt 20 N (giới hạn cơ cấu chấp hành của gripper trong mô hình)")
    if not 0.0 < LIMITS.crush_margin <= 1.0:
        fail("crush_margin phải trong (0, 1]")
    if DEFAULT_CAMERA not in CAMERA_IDS:
        fail("DEFAULT_CAMERA không có trong CAMERAS")
    if VAULT.min_trials > len(VAULT.validation_seeds):
        fail("validation_seeds phải có ít nhất min_trials phần tử")


def physics_fingerprint() -> str:
    """SHA-256 của mọi tham số ảnh hưởng tới kết quả vật lý. Đổi chúng làm hết hạn kinh nghiệm đã VERIFIED."""
    payload = {
        "parcels": [asdict(p) for p in PARCELS],
        "bins": [asdict(b) for b in BINS],
        "limits": asdict(LIMITS),
        "grip": GRIP_FORCE_N,
        "speed": SPEED_MPS,
    }
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


validate_config()
