"""
V-Mimic v10.3 — Enterprise Line Profile & Custom SKU Catalog
------------------------------------------------------------
Allows non-tech enterprise technicians and System Integrators (SI) to define
custom product SKUs (boxes or cylinders, dimensions clamped to parallel-jaw
gripper limits, mass, fragile force limit, Vietnamese voice aliases, and
collision-free HSV color slots) and switch 1-click between:
  - `vnpt_equipment`       : Default 4-item VNPT Internet kit (Problem 05 beachhead)
  - `pharma_box_line`      : Sample B2B pharmaceutical packaging line (box + cylinder)
  - `electronics_kit_line` : Sample SME electronics kitting line
  - Any custom SKUs saved to `outputs/v10_1_skus/profiles.json`
"""

from __future__ import annotations

import copy
import json
import re
import threading
import unicodedata
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_SKU_DIR = ROOT_DIR / "outputs" / "v10_1_skus"

ShapeKind = Literal["box", "cylinder"]
ColorSlot = Literal[
    "ivory_led",
    "charcoal_dark",
    "amber_orange",
    "cyan_teal",
    "emerald_green",
    "magenta_violet",
]

# 6 collision-free visual color slots (distinct from tray_red H<=10|>=170,
# tray_blue H in [100..128], and orange obstacle H in [7..18])
COLOR_SLOTS: dict[str, dict[str, Any]] = {
    "ivory_led": {
        "label_vi": "Trắng (dải đánh dấu xanh lá)",
        "rgba": "0.97 0.98 0.99 1",
        "hex": "#f1f5f9",
        "has_led_strip": True,
    },
    "charcoal_dark": {
        "label_vi": "Đen xám công nghiệp",
        "rgba": "0.13 0.15 0.19 1",
        "hex": "#334155",
        "has_led_strip": False,
    },
    "amber_orange": {
        "label_vi": "Vàng hổ phách",
        "rgba": "0.95 0.68 0.08 1",
        "hex": "#f59e0b",
        "has_led_strip": False,
    },
    "cyan_teal": {
        "label_vi": "Xanh ngọc (Cyan)",
        "rgba": "0.08 0.78 0.90 1",
        "hex": "#06b6d4",
        "has_led_strip": False,
    },
    "emerald_green": {
        "label_vi": "Xanh lục bảo",
        "rgba": "0.10 0.74 0.34 1",
        "hex": "#10b981",
        "has_led_strip": False,
    },
    "magenta_violet": {
        "label_vi": "Tím công nghiệp",
        "rgba": "0.64 0.28 0.88 1",
        "hex": "#a855f7",
        "has_led_strip": False,
    },
}

# Physical gripper envelope constraints (6-DOF max gap 90 mm, 7-DOF 96 mm; pad clearance margin)
MIN_GRASP_WIDTH_MM = 22.0
MAX_GRASP_WIDTH_MM = 68.0
MAX_LENGTH_MM = 82.0
MIN_HEIGHT_MM = 14.0
MAX_HEIGHT_MM = 58.0
MIN_MASS_G = 15.0
MAX_MASS_G = 300.0
MIN_FORCE_LIMIT_N = 15.0
MAX_FORCE_LIMIT_N = 38.0

_DEFAULT_SPAWN_SLOTS: tuple[tuple[float, float], ...] = (
    (0.04, 0.08),
    (0.03, -0.09),
    (-0.03, 0.00),
    (0.10, -0.01),
    (-0.04, 0.14),
    (0.01, -0.17),
)


def slugify_sku_id(text: str) -> str:
    raw = (text or "").strip().lower().replace("đ", "d")
    decomposed = unicodedata.normalize("NFD", raw)
    ascii_only = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    slug = re.sub(r"[^a-z0-9]+", "_", ascii_only).strip("_")
    if not slug:
        raise ValueError("Mã SKU không hợp lệ (cần ít nhất 1 chữ cái hoặc số).")
    if slug[0].isdigit():
        slug = f"sku_{slug}"
    return slug[:36]


@dataclass
class SkuSpec:
    sku_id: str
    label_vi: str
    voice_aliases: list[str]
    shape: ShapeKind = "box"
    length_mm: float = 56.0
    width_mm: float = 42.0
    height_mm: float = 28.0
    mass_g: float = 80.0
    force_limit_n: float = 28.0
    fragile: bool = False
    color_slot: ColorSlot = "amber_orange"
    category: str = "line_standard"
    default_xy: tuple[float, float] = (0.04, 0.08)

    def validate(self) -> "SkuSpec":
        self.sku_id = slugify_sku_id(self.sku_id)
        self.label_vi = re.sub(r"\s+", " ", (self.label_vi or "").strip())
        if not self.label_vi:
            raise ValueError("Tên hiển thị SKU không được để trống.")
        if self.shape not in ("box", "cylinder"):
            raise ValueError(f"Hình dạng phải là 'box' hoặc 'cylinder', nhận: {self.shape}")
        if self.color_slot not in COLOR_SLOTS:
            raise ValueError(f"Màu nhận diện không hợp lệ: {self.color_slot}")

        l_mm = float(self.length_mm)
        w_mm = float(self.width_mm)
        h_mm = float(self.height_mm)
        if self.shape == "cylinder":
            # Keep cylindrical footprint symmetric (diameter = width_mm or min(l, w))
            diam = min(l_mm, w_mm) if abs(l_mm - w_mm) > 1e-6 else w_mm
            l_mm = diam
            w_mm = diam
            self.length_mm = round(diam, 1)
            self.width_mm = round(diam, 1)
        else:
            if w_mm > l_mm:
                l_mm, w_mm = w_mm, l_mm
            self.length_mm = round(l_mm, 1)
            self.width_mm = round(w_mm, 1)
        self.height_mm = round(h_mm, 1)

        grasp_w = min(l_mm, w_mm)
        if not (MIN_GRASP_WIDTH_MM <= grasp_w <= MAX_GRASP_WIDTH_MM):
            raise ValueError(
                f"Bề rộng kẹp ({grasp_w:.1f} mm) phải nằm trong [{MIN_GRASP_WIDTH_MM:.0f}, {MAX_GRASP_WIDTH_MM:.0f}] mm "
                "để phù hợp độ mở ngàm 2 ngón của robot."
            )
        if not (MIN_GRASP_WIDTH_MM <= max(l_mm, w_mm) <= MAX_LENGTH_MM):
            raise ValueError(f"Chiều dài ({max(l_mm, w_mm):.1f} mm) phải trong [{MIN_GRASP_WIDTH_MM:.0f}, {MAX_LENGTH_MM:.0f}] mm.")
        if not (MIN_HEIGHT_MM <= h_mm <= MAX_HEIGHT_MM):
            raise ValueError(f"Chiều cao ({h_mm:.1f} mm) phải trong [{MIN_HEIGHT_MM:.0f}, {MAX_HEIGHT_MM:.0f}] mm.")

        self.mass_g = round(float(self.mass_g), 1)
        if not (MIN_MASS_G <= self.mass_g <= MAX_MASS_G):
            raise ValueError(f"Khối lượng ({self.mass_g:.1f} g) phải trong [{MIN_MASS_G:.0f}, {MAX_MASS_G:.0f}] g.")

        self.force_limit_n = round(float(self.force_limit_n), 1)
        if not (MIN_FORCE_LIMIT_N <= self.force_limit_n <= MAX_FORCE_LIMIT_N):
            raise ValueError(
                f"Giới hạn lực vỡ ({self.force_limit_n:.1f} N) phải trong [{MIN_FORCE_LIMIT_N:.0f}, {MAX_FORCE_LIMIT_N:.0f}] N."
            )

        cleaned_aliases: list[str] = []
        for a in list(self.voice_aliases or []) + [self.label_vi.lower()]:
            s = re.sub(r"\s+", " ", str(a or "").strip().lower())
            if s and s not in cleaned_aliases:
                cleaned_aliases.append(s)
        self.voice_aliases = cleaned_aliases
        self.fragile = bool(self.fragile or self.force_limit_n <= 22.0)
        return self

    def to_env_spec(self) -> dict[str, Any]:
        slot = COLOR_SLOTS[self.color_slot]
        hx = round((self.length_mm / 1000.0) * 0.5, 4)
        hy = round((self.width_mm / 1000.0) * 0.5, 4)
        hz = round((self.height_mm / 1000.0) * 0.5, 4)
        return {
            "half_size": (hx, hy, hz),
            "shape": self.shape,
            "mass": round(self.mass_g / 1000.0, 4),
            "fragile": bool(self.fragile),
            "force_limit_n": float(self.force_limit_n),
            "rgba": slot["rgba"],
            "has_led_strip": bool(slot["has_led_strip"]),
            "color_slot": self.color_slot,
            "category": self.category,
            "label_vi": self.label_vi,
            "voice_aliases": list(self.voice_aliases),
            "default_xy": (float(self.default_xy[0]), float(self.default_xy[1])),
        }

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["default_xy"] = [round(float(self.default_xy[0]), 4), round(float(self.default_xy[1]), 4)]
        return d

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SkuSpec":
        xy = data.get("default_xy") or (0.04, 0.08)
        return cls(
            sku_id=str(data["sku_id"]),
            label_vi=str(data["label_vi"]),
            voice_aliases=list(data.get("voice_aliases") or []),
            shape=str(data.get("shape", "box")),  # type: ignore[arg-type]
            length_mm=float(data.get("length_mm", 56.0)),
            width_mm=float(data.get("width_mm", 42.0)),
            height_mm=float(data.get("height_mm", 28.0)),
            mass_g=float(data.get("mass_g", 80.0)),
            force_limit_n=float(data.get("force_limit_n", 28.0)),
            fragile=bool(data.get("fragile", False)),
            color_slot=str(data.get("color_slot", "amber_orange")),  # type: ignore[arg-type]
            category=str(data.get("category", "line_standard")),
            default_xy=(float(xy[0]), float(xy[1])),
        ).validate()


@dataclass
class LineProfile:
    profile_id: str
    name_vi: str
    industry_vi: str
    description_vi: str
    builtin: bool = False
    tray_labels_vi: dict[str, str] = field(
        default_factory=lambda: {"tray_red": "Khay Đỏ", "tray_blue": "Khay Xanh"}
    )
    items: list[SkuSpec] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "profile_id": self.profile_id,
            "name_vi": self.name_vi,
            "industry_vi": self.industry_vi,
            "description_vi": self.description_vi,
            "builtin": self.builtin,
            "tray_labels_vi": dict(self.tray_labels_vi),
            "items": [it.to_dict() for it in self.items],
        }

    def to_env_item_specs(self) -> dict[str, dict[str, Any]]:
        return {it.sku_id: it.to_env_spec() for it in self.items}

    def voice_alias_map(self) -> dict[str, str]:
        """Returns `{sku_id: regex_pattern}` for Vietnamese speech & kit commands."""
        out: dict[str, str] = {}
        for it in self.items:
            parts: list[str] = []
            for a in it.voice_aliases:
                clean = a.strip()
                if not clean:
                    continue
                # Preserve existing regex tokens for builtin VNPT items
                if any(ch in clean for ch in ("|", "?", "[")):
                    parts.append(clean)
                else:
                    parts.append(re.escape(clean))
            if parts:
                out[it.sku_id] = "|".join(dict.fromkeys(parts))
        return out

    def label_map(self) -> dict[str, str]:
        return {it.sku_id: it.label_vi for it in self.items}


def build_builtin_profiles() -> dict[str, LineProfile]:
    vnpt = LineProfile(
        profile_id="vnpt_equipment",
        name_vi="Dây chuyền Thiết bị Internet VNPT (Chuẩn Đề 05)",
        industry_vi="Viễn thông · Điểm giao dịch & Kho gom thiết bị",
        description_vi="Bộ 4 thiết bị chuẩn (Modem Wi-Fi, Nguồn 12V, Hộp cáp quang, Bộ SIM) — giữ tương thích 100% benchmark v10.2.",
        builtin=True,
        items=[
            SkuSpec(
                sku_id="vnpt_modem",
                label_vi="Modem Wi-Fi VNPT",
                voice_aliases=[r"modem|mô[ -]?đem|mô[ -]?đen|router|bộ phát|cục phát|wi-?fi"],
                shape="box",
                length_mm=72.0,
                width_mm=50.0,
                height_mm=28.0,
                mass_g=85.0,
                force_limit_n=22.0,
                fragile=True,
                color_slot="ivory_led",
                category="fiber_home",
                default_xy=(0.04, 0.08),
            ).validate(),
            SkuSpec(
                sku_id="power_adapter",
                label_vi="Nguồn 12V",
                voice_aliases=[r"nguồn|adapter|cục sạc|bộ sạc"],
                shape="box",
                length_mm=52.0,
                width_mm=40.0,
                height_mm=32.0,
                mass_g=115.0,
                force_limit_n=34.0,
                fragile=False,
                color_slot="charcoal_dark",
                category="fiber_home",
                default_xy=(0.03, -0.09),
            ).validate(),
            SkuSpec(
                sku_id="cable_pack",
                label_vi="Hộp cáp quang/LAN",
                voice_aliases=[r"cáp|dây mạng|dây lan"],
                shape="box",
                length_mm=48.0,
                width_mm=48.0,
                height_mm=28.0,
                mass_g=65.0,
                force_limit_n=30.0,
                fragile=False,
                color_slot="amber_orange",
                category="fiber_home",
                default_xy=(-0.03, 0.00),
            ).validate(),
            SkuSpec(
                sku_id="sim_kit",
                label_vi="Bộ SIM kích hoạt",
                voice_aliases=[r"sim"],
                shape="box",
                length_mm=56.0,
                width_mm=40.0,
                height_mm=22.0,
                mass_g=35.0,
                force_limit_n=20.0,
                fragile=True,
                color_slot="cyan_teal",
                category="express_business",
                default_xy=(0.10, -0.01),
            ).validate(),
        ],
    )

    pharma = LineProfile(
        profile_id="pharma_box_line",
        name_vi="Dây chuyền Đóng gói Dược phẩm (Mẫu Doanh nghiệp B2B)",
        industry_vi="Dược phẩm · Đóng gói hộp & lọ nhẹ",
        description_vi="Ví dụ chuyển đổi dây chuyền không cần viết lại code: gồm hộp thuốc dễ vỡ, lọ vitamin hình trụ và vỉ viên nén.",
        builtin=True,
        tray_labels_vi={"tray_red": "Khay Đỏ (Đơn tiêu chuẩn)", "tray_blue": "Khay Xanh (Kiểm tra/Nhanh)"},
        items=[
            SkuSpec(
                sku_id="hop_thuoc_a",
                label_vi="Hộp thuốc A",
                voice_aliases=["hộp thuốc", "thuốc a", "hộp thuốc a"],
                shape="box",
                length_mm=68.0,
                width_mm=46.0,
                height_mm=26.0,
                mass_g=70.0,
                force_limit_n=20.0,
                fragile=True,
                color_slot="ivory_led",
                category="fiber_home",
                default_xy=(0.04, 0.08),
            ).validate(),
            SkuSpec(
                sku_id="lo_vitamin",
                label_vi="Lọ vitamin (trụ)",
                voice_aliases=["lọ vitamin", "vitamin", "lọ thuốc", "chai vitamin"],
                shape="cylinder",
                length_mm=44.0,
                width_mm=44.0,
                height_mm=42.0,
                mass_g=95.0,
                force_limit_n=28.0,
                fragile=False,
                color_slot="amber_orange",
                category="fiber_home",
                default_xy=(0.03, -0.09),
            ).validate(),
            SkuSpec(
                sku_id="vi_vien_nen",
                label_vi="Vỉ viên nén",
                voice_aliases=["vỉ thuốc", "viên nén", "vỉ viên nén"],
                shape="box",
                length_mm=56.0,
                width_mm=40.0,
                height_mm=22.0,
                mass_g=45.0,
                force_limit_n=20.0,
                fragile=True,
                color_slot="cyan_teal",
                category="express_business",
                default_xy=(-0.03, 0.00),
            ).validate(),
            SkuSpec(
                sku_id="goi_huong_dan",
                label_vi="Gói bông y tế",
                voice_aliases=["bông y tế", "gói bông", "băng gạc"],
                shape="box",
                length_mm=48.0,
                width_mm=42.0,
                height_mm=26.0,
                mass_g=55.0,
                force_limit_n=30.0,
                fragile=False,
                color_slot="emerald_green",
                category="fiber_home",
                default_xy=(0.10, -0.01),
            ).validate(),
        ],
    )

    electronics = LineProfile(
        profile_id="electronics_kit_line",
        name_vi="Dây chuyền Bộ Linh kiện & Phụ kiện SME",
        industry_vi="Điện tử nhẹ · Đóng bộ linh kiện",
        description_vi="Minh họa dây chuyền đóng bộ linh kiện cho doanh nghiệp SME (bo mạch cảm biến dễ vỡ, pin dự phòng, cáp USB-C).",
        builtin=True,
        items=[
            SkuSpec(
                sku_id="bo_mach_cam_bien",
                label_vi="Bo mạch cảm biến",
                voice_aliases=["bo mạch", "cảm biến", "mạch cảm biến"],
                shape="box",
                length_mm=64.0,
                width_mm=46.0,
                height_mm=24.0,
                mass_g=60.0,
                force_limit_n=20.0,
                fragile=True,
                color_slot="emerald_green",
                category="fiber_home",
                default_xy=(0.04, 0.08),
            ).validate(),
            SkuSpec(
                sku_id="pin_sac_du_phong",
                label_vi="Pin sạc dự phòng",
                voice_aliases=["pin", "pin sạc", "sạc dự phòng"],
                shape="box",
                length_mm=58.0,
                width_mm=42.0,
                height_mm=28.0,
                mass_g=120.0,
                force_limit_n=32.0,
                fragile=False,
                color_slot="charcoal_dark",
                category="fiber_home",
                default_xy=(0.03, -0.09),
            ).validate(),
            SkuSpec(
                sku_id="cap_usb_c",
                label_vi="Hộp cáp USB-C",
                voice_aliases=["cáp usb", "usb", "dây sạc"],
                shape="box",
                length_mm=48.0,
                width_mm=44.0,
                height_mm=26.0,
                mass_g=60.0,
                force_limit_n=30.0,
                fragile=False,
                color_slot="amber_orange",
                category="express_business",
                default_xy=(-0.03, 0.00),
            ).validate(),
        ],
    )
    return {p.profile_id: p for p in (vnpt, pharma, electronics)}


class LineProfileRegistry:
    """Thread-safe JSON persistence for enterprise line profiles & custom SKUs."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path is not None else (DEFAULT_SKU_DIR / "profiles.json")
        self._lock = threading.Lock()
        self._builtins = build_builtin_profiles()

    def _load_unlocked(self) -> dict[str, Any]:
        base = {
            "active_profile_id": "vnpt_equipment",
            "custom_overrides": {},
        }
        if not self.path.exists():
            return base
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                base["active_profile_id"] = str(raw.get("active_profile_id", "vnpt_equipment"))
                ov = raw.get("custom_overrides")
                if isinstance(ov, dict):
                    base["custom_overrides"] = ov
        except (OSError, json.JSONDecodeError):
            pass
        return base

    def _save_unlocked(self, data: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def _materialize_profiles_unlocked(self, state: dict[str, Any]) -> dict[str, LineProfile]:
        profiles = {pid: copy.deepcopy(p) for pid, p in self._builtins.items()}
        for pid, raw in state.get("custom_overrides", {}).items():
            if not isinstance(raw, dict):
                continue
            items = [SkuSpec.from_dict(it) for it in raw.get("items", [])]
            if not items:
                continue
            profiles[pid] = LineProfile(
                profile_id=pid,
                name_vi=str(raw.get("name_vi", pid)),
                industry_vi=str(raw.get("industry_vi", "Doanh nghiệp tùy biến")),
                description_vi=str(raw.get("description_vi", "")),
                builtin=bool(pid in self._builtins),
                tray_labels_vi=dict(raw.get("tray_labels_vi") or {"tray_red": "Khay Đỏ", "tray_blue": "Khay Xanh"}),
                items=items,
            )
        return profiles

    def get_active_profile_id(self) -> str:
        with self._lock:
            st = self._load_unlocked()
            profs = self._materialize_profiles_unlocked(st)
            aid = st.get("active_profile_id", "vnpt_equipment")
            return aid if aid in profs else "vnpt_equipment"

    def get_active_profile(self) -> LineProfile:
        with self._lock:
            st = self._load_unlocked()
            profs = self._materialize_profiles_unlocked(st)
            aid = st.get("active_profile_id", "vnpt_equipment")
            return profs.get(aid, profs["vnpt_equipment"])

    def get_profile(self, profile_id: str) -> LineProfile | None:
        with self._lock:
            st = self._load_unlocked()
            return self._materialize_profiles_unlocked(st).get(profile_id)

    def list_profiles(self) -> dict[str, Any]:
        with self._lock:
            st = self._load_unlocked()
            profs = self._materialize_profiles_unlocked(st)
            aid = st.get("active_profile_id", "vnpt_equipment")
            if aid not in profs:
                aid = "vnpt_equipment"
            return {
                "active_profile_id": aid,
                "active_profile": profs[aid].to_dict(),
                "profiles": [p.to_dict() for p in profs.values()],
                "color_slots": COLOR_SLOTS,
                "limits": {
                    "min_grasp_width_mm": MIN_GRASP_WIDTH_MM,
                    "max_grasp_width_mm": MAX_GRASP_WIDTH_MM,
                    "max_length_mm": MAX_LENGTH_MM,
                    "min_height_mm": MIN_HEIGHT_MM,
                    "max_height_mm": MAX_HEIGHT_MM,
                    "min_mass_g": MIN_MASS_G,
                    "max_mass_g": MAX_MASS_G,
                    "min_force_limit_n": MIN_FORCE_LIMIT_N,
                    "max_force_limit_n": MAX_FORCE_LIMIT_N,
                },
            }

    def set_active_profile(self, profile_id: str) -> LineProfile:
        with self._lock:
            st = self._load_unlocked()
            profs = self._materialize_profiles_unlocked(st)
            if profile_id not in profs:
                raise ValueError(f"Không tìm thấy hồ sơ dây chuyền '{profile_id}'.")
            st["active_profile_id"] = profile_id
            self._save_unlocked(st)
            return profs[profile_id]

    def upsert_sku(
        self,
        *,
        profile_id: str | None = None,
        sku_id: str | None = None,
        label_vi: str,
        voice_aliases: list[str] | None = None,
        shape: ShapeKind = "box",
        length_mm: float = 56.0,
        width_mm: float = 42.0,
        height_mm: float = 28.0,
        mass_g: float = 80.0,
        force_limit_n: float = 28.0,
        fragile: bool = False,
        color_slot: ColorSlot = "emerald_green",
    ) -> tuple[LineProfile, SkuSpec]:
        with self._lock:
            st = self._load_unlocked()
            profs = self._materialize_profiles_unlocked(st)
            pid = profile_id or st.get("active_profile_id", "vnpt_equipment")
            if pid not in profs:
                raise ValueError(f"Không tìm thấy dây chuyền '{pid}'.")
            prof = profs[pid]
            final_id = slugify_sku_id(sku_id or label_vi)
            existing_idx = next((i for i, it in enumerate(prof.items) if it.sku_id == final_id), None)

            # Enforce distinct color slot per active line (so RGB-D HSV masks never collide!)
            used_slots = {it.color_slot for i, it in enumerate(prof.items) if i != existing_idx}
            if color_slot in used_slots:
                free = [s for s in COLOR_SLOTS if s not in used_slots]
                if not free:
                    raise ValueError("Dây chuyền đã dùng hết 6 khe màu nhận diện camera phân biệt.")
                raise ValueError(
                    f"Khe màu '{COLOR_SLOTS[color_slot]['label_vi']}' đã được dùng bởi SKU khác trên dây chuyền. "
                    f"Hãy chọn màu còn trống: {', '.join(free)}."
                )

            if existing_idx is not None:
                spawn_xy = prof.items[existing_idx].default_xy
            else:
                if len(prof.items) >= 6:
                    raise ValueError("Mỗi dây chuyền hỗ trợ tối đa 6 SKU trên mặt bàn mô phỏng.")
                spawn_xy = _DEFAULT_SPAWN_SLOTS[len(prof.items) % len(_DEFAULT_SPAWN_SLOTS)]

            sku = SkuSpec(
                sku_id=final_id,
                label_vi=label_vi,
                voice_aliases=list(voice_aliases or []),
                shape=shape,
                length_mm=length_mm,
                width_mm=width_mm,
                height_mm=height_mm,
                mass_g=mass_g,
                force_limit_n=force_limit_n,
                fragile=fragile,
                color_slot=color_slot,
                default_xy=spawn_xy,
            ).validate()

            if existing_idx is not None:
                prof.items[existing_idx] = sku
            else:
                prof.items.append(sku)

            st.setdefault("custom_overrides", {})[pid] = prof.to_dict()
            st["active_profile_id"] = pid
            self._save_unlocked(st)
            return prof, sku

    def delete_sku(self, sku_id: str, profile_id: str | None = None) -> LineProfile:
        with self._lock:
            st = self._load_unlocked()
            profs = self._materialize_profiles_unlocked(st)
            pid = profile_id or st.get("active_profile_id", "vnpt_equipment")
            if pid not in profs:
                raise ValueError(f"Không tìm thấy dây chuyền '{pid}'.")
            prof = profs[pid]
            kept = [it for it in prof.items if it.sku_id != sku_id]
            if len(kept) == len(prof.items):
                raise ValueError(f"Không tìm thấy SKU '{sku_id}' trong dây chuyền '{pid}'.")
            if not kept:
                raise ValueError("Dây chuyền phải có ít nhất 1 SKU.")
            prof.items = kept
            st.setdefault("custom_overrides", {})[pid] = prof.to_dict()
            self._save_unlocked(st)
            return prof

    def reset_profile_to_default(self, profile_id: str) -> LineProfile:
        with self._lock:
            st = self._load_unlocked()
            if profile_id not in self._builtins:
                raise ValueError(f"'{profile_id}' không phải hồ sơ mẫu có sẵn.")
            st.setdefault("custom_overrides", {}).pop(profile_id, None)
            self._save_unlocked(st)
            return copy.deepcopy(self._builtins[profile_id])
