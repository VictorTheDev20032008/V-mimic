"""Smart Micro-Hub: Franka Panda 7-DOF thật (model robosuite) + 4 khay rỗng + 6 kiện, chạy trên MuJoCo.

`ParcelWorld` sở hữu mô hình, trạng thái và phép đo vật lý. Nó KHÔNG biết về LLM, khay "đúng" hay luật nghiệp vụ.
`SceneRenderer` vẽ ảnh trên một luồng GL riêng từ bản sao trạng thái, nên không chặn vòng điều khiển.

Mọi kiện là vật rắn `freejoint`; robot chỉ giữ được kiện bằng ma sát của hai ngón kẹp.
"""

from __future__ import annotations

import importlib.util
import math
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

import mujoco
import numpy as np

from .config import (
    BIN_BY_ID,
    BINS,
    CAMERAS,
    LIMITS,
    LOOK,
    PARCEL_BY_ID,
    PARCELS,
    RGB,
    VIEW,
    WRIST_CAMERA_FOVY_DEG,
    WRIST_CAMERA_ID,
    BinSpec,
)
from .geometry import boxes_touch, wrap_half_turn

PHYSICS_DT = 0.002
SUBSTEPS_PER_TICK = 5
TICK_S = PHYSICS_DT * SUBSTEPS_PER_TICK  # 10 ms: một "tick" lệnh điều khiển

BASE_Z = 0.020
BIN_FLOOR_M = 0.006
HOME_QPOS = np.array([0.0, -math.pi / 4, 0.0, -3 * math.pi / 4, 0.0, math.pi / 2, math.pi / 4])
FLOOR_Z = -LOOK.table_height_m
PARK_Z = -6.0

OBSTACLE_RADIUS_M = 0.026
OBSTACLE_HEIGHT_M = 0.210
UPRIGHT_MIN_Z = 0.94  # cos góc nghiêng (khoảng 20°); thấp hơn là kiện đã nghiêng hoặc lật

# Bàn kẹp nhìn từ trên xuống, đo từ mesh va chạm của robosuite: (nửa dọc theo cạnh dài kiện, nửa ngang theo hướng hai ngón).
HAND_HALF_M = (0.032, 0.104)
FINGER_TIP_BELOW_GRIP = 0.0092

# Bộ điều khiển mô-men khớp: tau = M (kp e + kd de) + bias, kẹp trần theo actuator của model.
_KP, _KD = 2500.0, 100.0
_DLS = 1e-5 * np.eye(6)


class PandaModelMissing(RuntimeError):
    """Không tìm thấy model Panda của robosuite. Không thay bằng tay giả."""


@dataclass(frozen=True)
class SceneSetup:
    """Cách bày bàn. `seed=0` là đúng vị trí trong config; seed khác thêm xê dịch, xoay, ma sát, khối lượng."""

    seed: int = 0
    stacked: tuple[tuple[str, str], ...] = ()  # ((kiện trên, kiện dưới), ...)
    obstacle_xy: tuple[float, float] | None = None
    missing_bins: tuple[str, ...] = ()


@dataclass
class ParcelState:
    id: str
    pos: np.ndarray  # tâm kiện
    yaw: float
    up_z: float  # 1 = nằm phẳng đúng chiều
    speed: float
    location: str
    on_top_of: str | None = None
    covered_by: str | None = None

    @property
    def upright(self) -> bool:
        return self.up_z > UPRIGHT_MIN_Z


# ----------------------------------------------------------------------------
# Dựng mô hình
# ----------------------------------------------------------------------------


def _rgba(c: RGB, a: float = 1.0) -> str:
    return " ".join(f"{v / 255:.4f}" for v in c) + f" {a:g}"


def _vec(*v: float) -> str:
    return " ".join(f"{x:.5f}" for x in v)


def _look_at_xyaxes(pos: tuple[float, float, float], target: tuple[float, float, float]) -> str:
    fwd = np.subtract(target, pos)
    fwd = fwd / np.linalg.norm(fwd)
    up = np.array([0.0, 0.0, 1.0]) if abs(fwd[2]) < 0.999 else np.array([-1.0, 0.0, 0.0])
    right = np.cross(fwd, up)
    right /= np.linalg.norm(right)
    return _vec(*right, *np.cross(right, fwd))


def panda_available() -> bool:
    """Máy này có model Panda của robosuite không (chỉ tìm tệp, không nạp gì)."""
    try:
        return bool(_panda_assets())
    except PandaModelMissing:
        return False


def _panda_assets() -> Path:
    spec = importlib.util.find_spec("robosuite")
    root = Path(spec.origin).parent / "models" / "assets" if spec and spec.origin else None
    if root is None or not (root / "robots/panda/robot.xml").exists():
        raise PandaModelMissing("Cần gói `robosuite` (>=1.4.1,<1.6.0) để có model Franka Panda thật")
    return root


def _load_part(path: Path, *, visual: bool) -> mujoco.MjSpec:
    spec = mujoco.MjSpec.from_file(str(path))
    for mesh in spec.meshes:
        mesh.file = str((path.parent / mesh.file).resolve())
    if not visual:  # bản headless: bỏ mesh trang trí, giữ nguyên khối lượng và mesh va chạm
        for geom in list(spec.geoms):
            if geom.group == 1:
                spec.delete(geom)
        used = {g.meshname for g in spec.geoms}
        for mesh in list(spec.meshes):
            if mesh.name not in used:
                spec.delete(mesh)
    return spec


class _Scene:
    """Gom chuỗi MJCF của hiện trường. Vật trang trí luôn có contype=conaffinity=0."""

    def __init__(self, visual: bool) -> None:
        self.visual = visual
        self.assets: list[str] = []
        self.world: list[str] = []

    def deco(self, type_: str, pos: str, size: str, rgba: str = "", *, material: str = "", extra: str = "") -> str:
        if not self.visual:
            return ""
        look = f'material="{material}"' if material else f'rgba="{rgba}"'
        return f'<geom type="{type_}" pos="{pos}" size="{size}" {look} contype="0" conaffinity="0" group="1" mass="0" {extra}/>'

    def solid(self, name: str, type_: str, pos: str, size: str, rgba: str, extra: str = "") -> str:
        return f'<geom name="{name}" type="{type_}" pos="{pos}" size="{size}" rgba="{rgba}" group="2" {extra}/>'


def _bin_body(s: _Scene, b: BinSpec) -> str:
    ix, iy = b.inner_size_m
    t, h = b.wall_thickness_m, b.wall_height_m
    hx, hy = ix / 2, iy / 2
    color = _rgba(b.color)
    # Đáy lót mềm của KHAY A: solref dài hơn và tắt dần mạnh hơn nên giảm xung khi đặt.
    floor_solref = 'solref="0.018 1.4"' if b.soft_floor else 'solref="0.012 1"'
    floor_color = _rgba((120, 146, 178)) if b.soft_floor else _rgba(tuple(int(c * 0.45 + 20) for c in b.color))  # type: ignore[arg-type]
    wall_z = h / 2
    geoms = [
        s.solid(f"{b.id}_floor", "box", _vec(0, 0, BIN_FLOOR_M / 2), _vec(hx + t, hy + t, BIN_FLOOR_M / 2), floor_color, floor_solref),
        s.solid(f"{b.id}_wall_xm", "box", _vec(-hx - t / 2, 0, wall_z), _vec(t / 2, hy + t, h / 2), color),
        s.solid(f"{b.id}_wall_xp", "box", _vec(hx + t / 2, 0, wall_z), _vec(t / 2, hy + t, h / 2), color),
        s.solid(f"{b.id}_wall_ym", "box", _vec(0, -hy - t / 2, wall_z), _vec(hx, t / 2, h / 2), color),
        s.solid(f"{b.id}_wall_yp", "box", _vec(0, hy + t / 2, wall_z), _vec(hx, t / 2, h / 2), color),
    ]
    rim = _rgba(tuple(min(255, int(c * 0.6 + 100)) for c in b.color))  # type: ignore[arg-type]
    rim_mat = "m_hazard" if b.hazard_rim else ""
    for sx in (-1, 1):
        geoms.append(s.deco("box", _vec(sx * (hx + t / 2), 0, h + 0.0012), _vec(t / 2 + 0.0015, hy + t + 0.0015, 0.0014), rim, material=rim_mat))
    for sy in (-1, 1):
        geoms.append(s.deco("box", _vec(0, sy * (hy + t / 2), h + 0.0012), _vec(hx, t / 2 + 0.0015, 0.0014), rim, material=rim_mat))
        # Tay cầm
        geoms.append(s.deco("capsule", _vec(0, sy * (hy + t + 0.007), h * 0.72), "0.0038 0.028", _rgba((24, 26, 32)), extra='euler="0 1.5708 0"'))
    # Biển tên đứng phía sau khay, hơi ngả lên phía người xem
    tilt = math.radians(24)
    sign_x, sign_z = -hx - t - 0.012, h + 0.030
    geoms.append(
        s.deco("box", _vec(sign_x, 0, sign_z), _vec(0.105, 0.0305, 0.0022), material=f"m_sign_{b.id}",
               extra=f'xyaxes="0 1 0 {_vec(-math.sin(tilt), 0, math.cos(tilt))}"')
    )
    for sy in (-0.07, 0.07):
        geoms.append(s.deco("box", _vec(sign_x + 0.002, sy, h * 0.55), _vec(0.003, 0.005, h * 0.55), _rgba((40, 44, 54))))
    return f'<body name="{b.id}" mocap="true" pos="{_vec(*b.center_xy, 0)}">{"".join(geoms)}</body>'


def _parcel_body(s: _Scene, idx: int) -> str:
    p = PARCELS[idx]
    w, length, h = p.size_m
    hx, hy, hz = length / 2, w / 2, h / 2  # trục x thân = cạnh dài, trục y = cạnh kẹp
    e = 0.0003
    faces = [
        s.deco("box", _vec(0, 0, hz), _vec(hy, hx, e), material=f"m_{p.id}_top", extra='xyaxes="0 1 0 -1 0 0"'),
        s.deco("box", _vec(hx, 0, 0), _vec(hy, hz, e), material=f"m_{p.id}_front", extra='xyaxes="0 1 0 0 0 1"'),
        s.deco("box", _vec(-hx, 0, 0), _vec(hy, hz, e), material=f"m_{p.id}_front", extra='xyaxes="0 -1 0 0 0 1"'),
        s.deco("box", _vec(0, hy, 0), _vec(hx, hz, e), material=f"m_{p.id}_side", extra='xyaxes="-1 0 0 0 0 1"'),
        s.deco("box", _vec(0, -hy, 0), _vec(hx, hz, e), material=f"m_{p.id}_side", extra='xyaxes="1 0 0 0 0 1"'),
    ]
    solid = s.solid(f"{p.id}_box", "box", "0 0 0", _vec(hx, hy, hz), _rgba(p.color),
                    f'mass="{p.mass_kg}" friction="0.9 0.01 0.0005" solref="0.012 1.1" condim="4"')
    x, y = p.start_xy
    return f'<body name="{p.id}" pos="{_vec(x, y, hz)}"><freejoint name="{p.id}_free"/>{solid}{"".join(faces)}</body>'


def _hub_decor(s: _Scene) -> None:
    """Khung bàn, băng chuyền, vạch cảnh báo, LED, nút E-Stop, mannequin. Tất cả chỉ để nhìn."""
    x0, x1 = LOOK.table_x
    y0, y1 = LOOK.table_y
    cx, cy, hx, hy = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    steel, dark, rubber = _rgba((176, 184, 194)), _rgba(LOOK.frame_color), _rgba((14, 15, 18))
    w = s.world

    # Khung thép hộp + chân đế cao su
    for sx in (-1, 1):
        for sy in (-1, 1):
            px, py = cx + sx * (hx - 0.05), cy + sy * (hy - 0.05)
            w.append(s.deco("box", _vec(px, py, FLOOR_Z / 2 - 0.02), _vec(0.024, 0.024, -FLOOR_Z / 2 - 0.02), material="m_frame"))
            w.append(s.deco("cylinder", _vec(px, py, FLOOR_Z + 0.012), "0.042 0.012", rubber))
    for sy in (-1, 1):
        w.append(s.deco("box", _vec(cx, cy + sy * (hy - 0.05), FLOOR_Z * 0.72), _vec(hx - 0.07, 0.016, 0.022), material="m_frame"))
    w.append(s.deco("box", _vec(cx, cy, -0.052), _vec(hx - 0.02, hy - 0.02, 0.014), material="m_frame"))
    w.append(s.deco("box", _vec(x1 + 0.0015, cy, -0.019), _vec(0.002, hy, 0.019), _rgba((74, 82, 96))))

    # Gờ chắn sau: vạch thước + thanh LED trạng thái
    w.append(s.deco("box", _vec(x0 + 0.012, cy, 0.034), _vec(0.012, hy, 0.034), _rgba((58, 64, 76))))
    w.append(s.deco("box", _vec(x0 + 0.0245, cy, 0.018), _vec(hy, 0.012, 0.0006), material="m_ruler", extra='xyaxes="0 1 0 0 0 1"'))
    w.append(s.deco("box", _vec(x0 + 0.0125, cy, 0.0715), _vec(0.0055, hy - 0.02, 0.0040), material="m_led"))

    # Bệ CNC của robot + vòng LED
    w.append(s.deco("cylinder", _vec(-0.02, 0, 0.004), "0.158 0.004", _rgba((92, 100, 114))))
    w.append(s.deco("cylinder", _vec(-0.02, 0, 0.0092), "0.146 0.0024", material="m_led"))
    w.append(s.deco("cylinder", _vec(-0.02, 0, 0.0132), "0.137 0.0066", material="m_steel"))
    for k in range(8):
        a = k * math.pi / 4 + 0.2
        w.append(s.deco("cylinder", _vec(-0.02 + 0.126 * math.cos(a), 0.126 * math.sin(a), 0.0205), "0.0055 0.002", dark))

    # Thảm cao su vùng gắp
    mx, my = LOOK.pick_mat_center_xy
    sx, sy = LOOK.pick_mat_size_m
    w.append(s.deco("box", _vec(mx, my, 0.0002), _vec(sy / 2, sx / 2, 0.0006), material="m_mat", extra='xyaxes="0 1 0 -1 0 0"'))

    # Băng chuyền đầu vào: con lăn, thành nhôm, sọc cảnh báo, cổng quang
    bx0, bx1, by = mx + sx / 2 + 0.012, 1.12, 0.150
    bcx, bhx = (bx0 + bx1) / 2, (bx1 - bx0) / 2
    w.append(s.deco("box", _vec(bcx, 0, 0.002), _vec(bhx, by, 0.002), _rgba((26, 28, 34))))
    n = 15
    for i in range(n):
        rx = bx0 + 0.016 + i * (bx1 - bx0 - 0.032) / (n - 1)
        w.append(s.deco("cylinder", _vec(rx, 0, 0.012), _vec(0.0098, by - 0.006), material="m_steel", extra='euler="1.5708 0 0"'))
    for sgn in (-1, 1):
        w.append(s.deco("box", _vec(bcx, sgn * (by + 0.009), 0.014), _vec(bhx, 0.009, 0.020), material="m_steel"))
        w.append(s.deco("box", _vec(bcx, sgn * (by + 0.009), 0.0348), _vec(bhx, 0.0085, 0.0010), material="m_hazard"))
        w.append(s.deco("box", _vec(bx0 + 0.055, sgn * (by + 0.009), 0.072), _vec(0.009, 0.009, 0.040), dark))
        w.append(s.deco("sphere", _vec(bx0 + 0.055, sgn * (by - 0.001), 0.082), "0.0050", material="m_led"))
        w.append(s.deco("box", _vec(1.06, sgn * (by - 0.01), FLOOR_Z / 2 - 0.004), _vec(0.016, 0.016, -FLOOR_Z / 2 - 0.004), material="m_frame"))
    w.append(s.deco("box", _vec(bx0 + 0.055, 0, 0.116), _vec(0.009, by + 0.018, 0.006), dark))

    # Vùng cảnh báo người: bán nguyệt nét đứt trên mặt bàn + cột đèn
    zx, zy = LOOK.human_zone_center_xy
    r = LOOK.human_zone_radius_m
    slices = 22
    for i in range(slices):  # nửa hình tròn ghép từ các dải mỏng, không tràn khỏi mép bàn
        y = -r + (i + 0.5) * 2 * r / slices
        depth = math.sqrt(r * r - y * y)
        w.append(s.deco("box", _vec(zx - depth / 2, zy + y, 0.0012), _vec(depth / 2, r / slices, 0.0003), material="m_zone_fill"))
    dashes = 13
    for i in range(dashes):
        a = math.pi / 2 + (i + 0.5) * math.pi / dashes
        w.append(s.deco("box", _vec(zx + r * math.cos(a), zy + r * math.sin(a), 0.0016), _vec(0.0042, 0.0125, 0.0006), material="m_zone", extra=f'euler="0 0 {a:.4f}"'))
    tx, ty = x0 + 0.075, y1 - 0.065
    w.append(s.deco("cylinder", _vec(tx, ty, 0.008), "0.026 0.008", dark))
    w.append(s.deco("cylinder", _vec(tx, ty, 0.110), "0.008 0.100", material="m_steel"))
    for k, mat in enumerate(("m_tower_green", "m_tower_amber", "m_tower_red")):
        w.append(s.deco("cylinder", _vec(tx, ty, 0.228 + 0.036 * k), "0.0200 0.0165", material=mat))
    w.append(s.deco("cylinder", _vec(tx, ty, 0.325), "0.0205 0.0035", dark))

    # Nút E-Stop vật lý (góc phải)
    ex, ey = x1 - 0.065, y1 - 0.075
    w.append(s.deco("box", _vec(ex, ey, 0.014), _vec(0.045, 0.045, 0.014), material="m_estop", extra='xyaxes="0 1 0 -1 0 0"'))
    w.append(s.deco("cylinder", _vec(ex, ey, 0.034), "0.0150 0.008", dark))
    w.append(s.deco("cylinder", _vec(ex, ey, 0.047), "0.0270 0.0075", _rgba((214, 32, 40))))
    w.append(s.deco("ellipsoid", _vec(ex, ey, 0.054), "0.0265 0.0265 0.0080", _rgba((226, 44, 50))))

    # Người thao tác (chỉ hiện khi human_on)
    vest, skin, cloth = _rgba((255, 122, 24)), _rgba((224, 172, 138)), _rgba((38, 46, 66))
    stripe = _rgba((226, 240, 96))
    white = _rgba((250, 250, 252))
    person = [
        s.deco("capsule", _vec(0, -0.082, 0.42), "0.056 0.34", cloth), s.deco("capsule", _vec(0, 0.082, 0.42), "0.056 0.34", cloth),
        s.deco("ellipsoid", _vec(0, 0, 0.82), "0.098 0.142 0.100", cloth),
        s.deco("capsule", _vec(0, 0, 1.02), "0.098 0.12", vest), s.deco("ellipsoid", _vec(0, 0, 1.17), "0.112 0.172 0.190", vest),
        s.deco("capsule", "0 0 0", "0.056", vest, extra=f'fromto="{_vec(0, -0.150, 1.285, 0, 0.150, 1.285)}"'),
        s.deco("cylinder", _vec(0, 0, 0.965), "0.1005 0.014", stripe), s.deco("ellipsoid", _vec(0, 0, 1.110), "0.1140 0.1720 0.0150", stripe),
        s.deco("cylinder", _vec(0, 0, 1.360), "0.040 0.040", skin), s.deco("ellipsoid", _vec(-0.008, 0, 1.470), "0.084 0.076 0.104", skin),
        s.deco("ellipsoid", _vec(0, 0, 1.515), "0.104 0.096 0.074", white), s.deco("cylinder", _vec(-0.030, 0, 1.508), "0.100 0.005", white),
    ]
    for side, elbow, hand in ((-1, (-0.20, -0.215, 1.09), (-0.47, -0.120, 0.92)), (1, (-0.10, 0.225, 1.04), (-0.34, 0.170, 0.90))):
        shoulder = (0.0, side * 0.172, 1.280)
        person.append(s.deco("capsule", "0 0 0", "0.042", vest, extra=f'fromto="{_vec(*shoulder, *elbow)}"'))
        person.append(s.deco("capsule", "0 0 0", "0.032", skin, extra=f'fromto="{_vec(*elbow, *hand)}"'))
        person.append(s.deco("sphere", _vec(*hand), "0.040", _rgba((52, 58, 70))))
    w.append(f'<body name="person" mocap="true" pos="{_vec(zx + 0.02, LOOK.table_y[1] + 0.22, PARK_Z)}" euler="0 0 {math.pi / 2:.5f}">{"".join(person)}</body>')


def _materials(s: _Scene) -> None:
    from .textures import ensure_textures

    a = s.assets
    a.append(f'<texture type="skybox" builtin="gradient" rgb1="{_rgba(LOOK.sky_bottom)[:-2]}" rgb2="{_rgba(LOOK.sky_top)[:-2]}" width="256" height="1536"/>')
    plain = {"floor": 'texrepeat="7 7" specular="0.2"', "hazard": 'texrepeat="4 1" specular="0.2"'}
    for name, path in ensure_textures().items():
        a.append(f'<texture name="t_{name}" type="2d" file="{path.as_posix()}"/>')
        a.append(f'<material name="m_{name}" texture="t_{name}" {plain.get(name, "specular=" + chr(34) + "0.15" + chr(34) + " shininess=" + chr(34) + "0.2" + chr(34))}/>')
    flat = {
        "m_table": (LOOK.table_color, 'specular="0.35" shininess="0.55"'),
        "m_frame": (LOOK.frame_color, 'specular="0.15" shininess="0.1"'),
        "m_steel": ((182, 190, 200), 'specular="0.85" shininess="0.85"'),
        "m_led": (LOOK.led_idle, 'emission="0.9" specular="0"'),
        "m_zone": ((250, 204, 21), 'emission="0.35"'),
        "m_tower_green": ((30, 86, 62), 'emission="0.1"'),
        "m_tower_amber": ((96, 74, 24), 'emission="0.1"'),
        "m_tower_red": ((96, 34, 34), 'emission="0.1"'),
    }
    for name, (color, extra) in flat.items():
        a.append(f'<material name="{name}" rgba="{_rgba(color)}" {extra}/>')
    a.append(f'<material name="m_zone_fill" rgba="{_rgba((250, 204, 21), 0.16)}"/>')


def _build_mjcf(visual: bool) -> str:
    s = _Scene(visual)
    if visual:
        _materials(s)
        _hub_decor(s)
    x0, x1 = LOOK.table_x
    y0, y1 = LOOK.table_y
    table = s.solid("table", "box", _vec((x0 + x1) / 2, (y0 + y1) / 2, -0.019), _vec((x1 - x0) / 2, (y1 - y0) / 2, 0.019),
                    _rgba(LOOK.table_color), 'friction="0.8 0.01 0.0005"' + (' material="m_table"' if visual else ""))
    floor = (f'<geom name="floor" type="plane" pos="{_vec(0.4, 0, FLOOR_Z)}" size="7 7 0.1" group="2" '
             + ('material="m_floor"/>' if visual else 'rgba="0.2 0.2 0.2 1"/>'))
    cone = "".join(
        [s.solid("obstacle_col", "cylinder", _vec(0, 0, OBSTACLE_HEIGHT_M / 2), _vec(OBSTACLE_RADIUS_M, OBSTACLE_HEIGHT_M / 2), _rgba((244, 108, 28)))]
        + [s.deco("cylinder", _vec(0, 0, z), _vec(OBSTACLE_RADIUS_M + 0.0008, 0.013), _rgba((248, 250, 252))) for z in (0.07, 0.13, 0.19)]
        + [s.deco("cylinder", _vec(0, 0, 0.004), _vec(0.050, 0.004), _rgba((30, 32, 38)))]
    )
    cams = "".join(
        f'<camera name="{c.id}" pos="{_vec(*c.pos)}" xyaxes="{_look_at_xyaxes(c.pos, c.look_at)}" fovy="{c.fovy_deg}"/>' for c in CAMERAS
    )
    k, f, r = LOOK.key_light, LOOK.fill_light, LOOK.rim_light
    lights = (
        f'<light name="key" pos="1.3 -1.1 2.3" dir="-0.45 0.50 -1" directional="true" castshadow="true" diffuse="{k} {k} {k * 0.96}" specular="0.35 0.35 0.35"/>'
        f'<light name="fill" pos="0.9 1.8 1.8" dir="-0.3 -0.9 -1" directional="true" castshadow="false" diffuse="{f * 0.92} {f * 0.96} {f}" specular="0.1 0.1 0.1"/>'
        f'<light name="rim" pos="-1.4 0 1.9" dir="0.9 0 -0.9" directional="true" castshadow="false" diffuse="{r * 0.9} {r} {r}" specular="0.25 0.25 0.3"/>'
    )
    am = LOOK.ambient_light
    return f"""
<mujoco model="smart_micro_hub">
  <compiler angle="radian"/>
  <option timestep="{PHYSICS_DT}" integrator="implicitfast" cone="elliptic" impratio="10"><flag autoreset="disable"/></option>
  <size memory="12M"/>
  <visual>
    <global offwidth="{max(1280, VIEW.width)}" offheight="{max(960, VIEW.height)}"/>
    <headlight ambient="{am} {am} {am}" diffuse="0.05 0.05 0.05" specular="0 0 0"/>
    <quality shadowsize="4096" offsamples="4"/>
    <map znear="0.0032" zfar="1.1" shadowclip="0.2"/>
  </visual>
  <asset>{"".join(s.assets)}</asset>
  <worldbody>
    {lights}{cams}{floor}{table}{"".join(s.world)}
    {"".join(_bin_body(s, b) for b in BINS)}
    <body name="obstacle" mocap="true" pos="0 0 {PARK_Z}">{cone}</body>
    {"".join(_parcel_body(s, i) for i in range(len(PARCELS)))}
  </worldbody>
</mujoco>"""


@lru_cache(maxsize=2)
def _compiled_spec(visual: bool) -> mujoco.MjSpec:
    assets = _panda_assets()
    arm = _load_part(assets / "robots/panda/robot.xml", visual=visual)
    hand = _load_part(assets / "grippers/panda_gripper.xml", visual=visual)
    for joint in arm.joints:
        joint.armature = 0.1  # quán tính rotor quy đổi, như MuJoCo Menagerie dùng cho Panda
    flange = arm.body("right_hand")
    if visual:
        for cam in list(arm.cameras):
            arm.delete(cam)
        tilt = math.radians(20)  # đặt phía đế robot, chúi về hai đầu ngón; chữ trên kiện đọc xuôi
        back = np.array([-math.sin(tilt), 0.0, -math.cos(tilt)])
        right = np.array([0.0, -1.0, 0.0])
        wrist_quat = np.zeros(4)
        mujoco.mju_mat2Quat(wrist_quat, np.column_stack([right, np.cross(back, right), back]).flatten())
        flange.add_camera(name=WRIST_CAMERA_ID, pos=[-0.095, 0.0, -0.01], quat=wrist_quat, fovy=WRIST_CAMERA_FOVY_DEG)
    arm.attach(hand, prefix="", frame=flange.add_frame())
    world = mujoco.MjSpec.from_string(_build_mjcf(visual))
    world.attach(arm, prefix="panda_", frame=world.worldbody.add_frame(pos=[0, 0, BASE_Z]))
    return world


# ----------------------------------------------------------------------------
# Thế giới vật lý
# ----------------------------------------------------------------------------


@dataclass
class Peaks:
    """Lực đỉnh kể từ lần `reset_peaks()` gần nhất, đo ở MỌI bước vật lý (gồm cả xung va chạm)."""

    robot_env_n: float = 0.0
    robot_env_with: str | None = None


class ParcelWorld:
    ARM_DOF = 7

    def __init__(self, *, visual: bool = False) -> None:
        self.visual = visual
        self.model = _compiled_spec(visual).compile()
        self.data = mujoco.MjData(self.model)
        m = self.model
        self._gid = lambda n: mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_GEOM, n)
        self._bid = lambda n: mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, n)
        self._site = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_SITE, "panda_grip_site")
        self._finger_q = [m.joint(f"panda_finger_joint{i}").qposadr[0] for i in (1, 2)]
        self._finger_act = [m.actuator(f"panda_gripper_finger_joint{i}").id for i in (1, 2)]
        self._arm_act = np.array([m.actuator(f"panda_torq_j{i}").id for i in range(1, 8)])
        self._arm_q = np.array([m.joint(f"panda_joint{i}").qposadr[0] for i in range(1, 8)])
        self._arm_v = np.array([m.joint(f"panda_joint{i}").dofadr[0] for i in range(1, 8)])
        self.joint_range = m.jnt_range[[m.joint(f"panda_joint{i}").id for i in range(1, 8)]].copy()
        self._tau_max = m.actuator_ctrlrange[self._arm_act, 1].copy()
        self._parcel_body = {p.id: self._bid(p.id) for p in PARCELS}
        self._parcel_q = {p.id: m.joint(f"{p.id}_free").qposadr[0] for p in PARCELS}
        self._parcel_v = {p.id: m.joint(f"{p.id}_free").dofadr[0] for p in PARCELS}
        self._mocap = {n: m.body_mocapid[self._bid(n)] for n in [*BIN_BY_ID, "obstacle"]}
        self._base_mass = {p.id: float(m.body_mass[self._parcel_body[p.id]]) for p in PARCELS}
        self._base_inertia = {p.id: m.body_inertia[self._parcel_body[p.id]].copy() for p in PARCELS}
        self._M = np.zeros((m.nv, m.nv))
        self._arm_block = np.ix_(self._arm_v, self._arm_v)
        self._ik_data = mujoco.MjData(m)
        self._jacp, self._jacr = np.zeros((3, m.nv)), np.zeros((3, m.nv))
        self._map_geoms()
        self.peaks = Peaks()
        self._parcel_peak = np.zeros(len(PARCELS))
        self.missing_bins: set[str] = set()
        self.revision = 0  # tăng mỗi lần đặt lại bàn
        self.layout_revision = 0  # tăng mỗi lần khay hoặc vật cản đổi chỗ
        self.reset(SceneSetup())

    # -- nhóm geom để cộng lực ------------------------------------------------

    def _map_geoms(self) -> None:
        m = self.model
        names = ["other", *(p.id for p in PARCELS), "left_finger", "right_finger", "hand", "arm", *BIN_BY_ID, "obstacle", "table", "floor"]
        self._owners = names
        idx = {n: i for i, n in enumerate(names)}
        owner = np.zeros(m.ngeom, dtype=np.int64)
        for g in range(m.ngeom):
            body = m.body(m.geom_bodyid[g]).name
            geom = m.geom(g).name
            if body in idx:
                owner[g] = idx[body]
            elif geom in idx:
                owner[g] = idx[geom]
            elif "leftfinger" in body or "finger_joint1" in body:
                owner[g] = idx["left_finger"]
            elif "rightfinger" in body or "finger_joint2" in body:
                owner[g] = idx["right_finger"]
            elif "right_gripper" in body or "right_hand" in body:
                owner[g] = idx["hand"]
            elif body.startswith("panda_"):
                owner[g] = idx["arm"]
        self._owner_of_geom = owner
        solid = (m.geom_contype > 0) | (m.geom_conaffinity > 0)
        self._arm_geoms = [int(g) for g in np.flatnonzero((owner == idx["arm"]) & solid)]
        self._obstacle_geom = int(np.flatnonzero((owner == idx["obstacle"]) & solid)[0])
        self._oi = idx
        self._robot_env_block = np.ix_([idx[n] for n in ("left_finger", "right_finger", "hand", "arm")], [idx[n] for n in (*BIN_BY_ID, "obstacle", "table", "floor")])
        self._robot_owners = np.array([idx[n] for n in ("left_finger", "right_finger", "hand", "arm")])
        self._env_owners = np.array([idx[n] for n in (*BIN_BY_ID, "obstacle", "table", "floor")])

    def _contact_matrix(self) -> np.ndarray:
        """F[i, j] = tổng lực pháp tuyến giữa nhóm i và j ở bước hiện tại (đối xứng)."""
        n = len(self._owners)
        contact = self.data.contact
        adr = contact.efc_address
        ok = adr >= 0
        pairs = self._owner_of_geom[contact.geom[ok]]
        half = np.bincount(pairs[:, 0] * n + pairs[:, 1], weights=self.data.efc_force[adr[ok]], minlength=n * n).reshape(n, n)
        return half + half.T

    # -- vòng đời cảnh ---------------------------------------------------------

    def reset(self, setup: SceneSetup) -> None:
        m, d = self.model, self.data
        unknown = [b for b in setup.missing_bins if b not in BIN_BY_ID]
        if unknown:
            raise ValueError(f"Khay không tồn tại: {unknown}")
        mujoco.mj_resetData(m, d)
        self.revision += 1
        self.missing_bins = set()
        rng = np.random.default_rng(setup.seed)
        jitter = setup.seed != 0
        for p in PARCELS:
            scale = float(rng.uniform(0.90, 1.12)) if jitter else 1.0
            b = self._parcel_body[p.id]
            m.body_mass[b] = self._base_mass[p.id] * scale
            m.body_inertia[b] = self._base_inertia[p.id] * scale
            m.geom_friction[self._gid(f"{p.id}_box"), 0] = 0.9 * (float(rng.uniform(0.75, 1.15)) if jitter else 1.0)
            dx, dy = rng.uniform(-0.012, 0.012, 2) if jitter else (0.0, 0.0)
            dyaw = float(rng.uniform(-9.0, 9.0)) if jitter else 0.0
            self._set_parcel_pose(p.id, (p.start_xy[0] + dx, p.start_xy[1] + dy, p.size_m[2] / 2 + 0.0005), math.radians(p.start_yaw_deg + dyaw))
        mujoco.mj_setConst(m, self._ik_data)
        d.qpos[self._arm_q] = HOME_QPOS
        d.qpos[self._finger_q] = (0.04, -0.04)
        for b in BINS:
            d.mocap_pos[self._mocap[b.id]] = (*b.center_xy, 0.0)
        d.mocap_pos[self._mocap["obstacle"]] = (0, 0, PARK_Z)
        for bin_id in setup.missing_bins:
            self._park_bin(bin_id)
        for upper, lower in setup.stacked:
            self._stack(upper, lower)
        if setup.obstacle_xy is not None:
            d.mocap_pos[self._mocap["obstacle"]] = (*setup.obstacle_xy, 0.0)
        self.layout_revision += 1
        mujoco.mj_forward(m, d)
        self.hold_here()
        self.set_gripper(0.08, LIMITS.max_grip_force_n)
        for _ in range(30):
            self.tick()
        self.reset_peaks()

    def _set_parcel_pose(self, pid: str, pos: tuple[float, float, float], yaw: float) -> None:
        q, v = self._parcel_q[pid], self._parcel_v[pid]
        self.data.qpos[q : q + 3] = pos
        self.data.qpos[q + 3 : q + 7] = (math.cos(yaw / 2), 0, 0, math.sin(yaw / 2))
        self.data.qvel[v : v + 6] = 0

    def _stack(self, upper: str, lower: str) -> None:
        up, low = PARCEL_BY_ID[upper], PARCEL_BY_ID[lower]
        q = self._parcel_q[lower]
        x, y, z = self.data.qpos[q : q + 3]
        self._set_parcel_pose(upper, (x, y, z + low.size_m[2] / 2 + up.size_m[2] / 2 + 0.0005), 0.0)

    # -- điều khiển ------------------------------------------------------------

    def hold_here(self) -> None:
        """Giữ tư thế khớp đo được ngay lúc này."""
        self._q_ref = self.data.qpos[self._arm_q].copy()
        self._q_prev = self._q_ref.copy()

    def set_joint_reference(self, q: np.ndarray) -> None:
        self._q_prev = self._q_ref
        self._q_ref = np.asarray(q, dtype=np.float64).copy()

    def set_gripper(self, opening_m: float, force_n: float) -> None:
        half = float(np.clip(opening_m / 2, 0.0, 0.04))
        force = float(np.clip(force_n, 0.0, LIMITS.max_grip_force_n))
        for act, sign in zip(self._finger_act, (1, -1)):
            self.model.actuator_forcerange[act] = (-force, force)
            self.data.ctrl[act] = sign * half

    def tick(self, payload_kg: float = 0.0) -> None:
        """Chạy đúng một tick điều khiển (10 ms) bằng mô-men khớp; đo lực ở từng bước vật lý."""
        m, d = self.model, self.data
        dq = (self._q_ref - self._q_prev) / TICK_S
        mujoco.mj_fullM(m, self._M, d.qM)  # ma trận quán tính đổi rất chậm nên tính một lần mỗi tick là đủ
        inertia = self._M[self._arm_block]
        payload_tau = np.zeros(self.ARM_DOF)
        if payload_kg > 0:
            jacp = np.zeros((3, m.nv))
            mujoco.mj_jacSite(m, d, jacp, None, self._site)
            payload_tau = jacp[2, self._arm_v] * payload_kg * 9.81
        for k in range(1, SUBSTEPS_PER_TICK + 1):
            mujoco.mj_step1(m, d)
            target = self._q_prev + (self._q_ref - self._q_prev) * (k / SUBSTEPS_PER_TICK)
            err = target - d.qpos[self._arm_q]
            derr = dq - d.qvel[self._arm_v]
            tau = inertia @ (_KP * err + _KD * derr) + d.qfrc_bias[self._arm_v] + payload_tau
            d.ctrl[self._arm_act] = np.clip(tau, -self._tau_max, self._tau_max)
            mujoco.mj_step2(m, d)
            self._measure_forces()
        self._q_prev = self._q_ref

    def _measure_forces(self) -> None:
        f = self._contact_matrix()
        np.maximum(self._parcel_peak, f[1 : 1 + len(PARCELS)].max(axis=1), out=self._parcel_peak)
        per_env = f[self._robot_env_block].sum(axis=0)
        k = int(per_env.argmax())
        if per_env[k] > self.peaks.robot_env_n:
            self.peaks.robot_env_n = float(per_env[k])
            self.peaks.robot_env_with = self._owners[self._env_owners[k]]
        self._last_forces = f

    def reset_peaks(self) -> None:
        self.peaks = Peaks()
        self._parcel_peak = np.zeros(len(PARCELS))
        self._measure_forces()

    # -- quan sát --------------------------------------------------------------

    @property
    def parcel_peaks(self) -> dict[str, float]:
        """Lực ép lớn nhất mà một vật khác tác dụng lên từng kiện, kể từ `reset_peaks()`."""
        return {p.id: float(f) for p, f in zip(PARCELS, self._parcel_peak)}

    @property
    def sim_time(self) -> float:
        return float(self.data.time)

    def eef_pos(self) -> np.ndarray:
        return self.data.site_xpos[self._site].copy()

    def eef_yaw(self) -> float:
        """Góc thật của bàn kẹp quanh trục z, KHÔNG quy về nửa vòng: quên nửa vòng thì IK sẽ quật cổ tay 180°."""
        return _site_yaw(self.data.site_xmat[self._site])

    def arm_qpos(self) -> np.ndarray:
        return self.data.qpos[self._arm_q].copy()

    def arm_speed(self) -> float:
        return float(np.abs(self.data.qvel[self._arm_v]).max())

    def gripper_opening(self) -> float:
        a, b = self.data.qpos[self._finger_q]
        return float(a - b)

    def gripper_command(self) -> tuple[float, float]:
        """(độ mở, lực) đang được ra lệnh. Bộ thực thi mới nối tiếp từ đây nên không làm rơi kiện đang giữ."""
        left, right = self._finger_act
        return float(self.data.ctrl[left] - self.data.ctrl[right]), float(self.model.actuator_forcerange[left][1])

    def finger_forces(self, pid: str) -> tuple[float, float]:
        i = self._oi[pid]
        return float(self._last_forces[i, self._oi["left_finger"]]), float(self._last_forces[i, self._oi["right_finger"]])

    def held_parcel(self) -> str | None:
        """Kiện đang bị CẢ HAI ngón ép (> 0.8 N mỗi bên)."""
        best, best_f = None, 0.8
        for p in PARCELS:
            f = min(self.finger_forces(p.id))
            if f > best_f:
                best, best_f = p.id, f
        return best

    def touches_robot(self, pid: str) -> bool:
        return bool(self._last_forces[self._oi[pid], self._robot_owners].max() > 0.0)

    def bin_center(self, bin_id: str) -> np.ndarray | None:
        if bin_id in self.missing_bins or bin_id not in BIN_BY_ID:
            return None
        return self.data.mocap_pos[self._mocap[bin_id]][:2].copy()

    def obstacle_xy(self) -> np.ndarray | None:
        pos = self.data.mocap_pos[self._mocap["obstacle"]]
        return pos[:2].copy() if pos[2] > PARK_Z / 2 else None

    def parcel_pose(self, pid: str) -> tuple[np.ndarray, float]:
        b = self._parcel_body[pid]
        rot = self.data.xmat[b].reshape(3, 3)
        return self.data.xpos[b].copy(), wrap_half_turn(math.atan2(rot[1, 0], rot[0, 0]))

    def _locate(self, pid: str, pos: np.ndarray, held: str | None) -> str:
        if held == pid:
            return "gripper"
        if pos[2] < -0.05:
            return "floor"
        for b in BINS:
            c = self.bin_center(b.id)
            if c is not None and abs(pos[0] - c[0]) <= b.inner_size_m[0] / 2 and abs(pos[1] - c[1]) <= b.inner_size_m[1] / 2:
                return b.id
        mx, my = LOOK.pick_mat_center_xy
        if abs(pos[0] - mx) <= LOOK.pick_mat_size_m[0] / 2 and abs(pos[1] - my) <= LOOK.pick_mat_size_m[1] / 2:
            return "pickup_zone"
        return "table"

    def parcels(self) -> dict[str, ParcelState]:
        held = self.held_parcel()
        out: dict[str, ParcelState] = {}
        for p in PARCELS:
            pos, yaw = self.parcel_pose(p.id)
            v = self._parcel_v[p.id]
            up = float(self.data.xmat[self._parcel_body[p.id]][8])
            out[p.id] = ParcelState(p.id, pos, yaw, up, float(np.linalg.norm(self.data.qvel[v : v + 3])), self._locate(p.id, pos, held))
        for a in PARCELS:
            for b in PARCELS:
                if a.id == b.id or held in (a.id, b.id):
                    continue
                sa, sb = out[a.id], out[b.id]
                gap = (sa.pos[2] - a.size_m[2] / 2) - (sb.pos[2] + b.size_m[2] / 2)
                if -0.012 < gap < 0.012 and _footprints_overlap(sa.pos, a.size_m, sb.pos, b.size_m):
                    sa.on_top_of, sb.covered_by = b.id, a.id
        return out

    def is_finite(self) -> bool:
        return bool(np.isfinite(self.data.qpos).all() and np.isfinite(self.data.qvel).all())

    # -- nhiễu do người vận hành chủ động gây ra (không phải robot) ---------------

    def _require_hand_away(self, xy: np.ndarray, half: tuple[float, float], top: float, what_vi: str) -> None:
        """Từ chối đổi chỗ một vật ngay dưới bàn kẹp đang hạ thấp: vật mocap dịch tức thời sẽ đâm xuyên tay robot."""
        eef, held = self.eef_pos(), self.held_parcel()
        half_hand, lowest = HAND_HALF_M, eef[2] - FINGER_TIP_BELOW_GRIP
        if held is not None:
            _, length, h = PARCEL_BY_ID[held].size_m
            half_hand = (max(half_hand[0], length / 2), half_hand[1])
            lowest = min(lowest, self.parcel_pose(held)[0][2] - h / 2)
        if lowest < top + 0.02 and boxes_touch(eef, self.eef_yaw(), half_hand, xy, 0.0, (half[0] + 0.01, half[1] + 0.01)):
            raise ValueError(f"Tay robot đang ở ngay {what_vi}, chờ robot rời chỗ đó rồi thử lại")

    def _require_hand_off_bins(self, *bin_ids: str) -> None:
        for bin_id in bin_ids:
            b, spot = BIN_BY_ID[bin_id], self.data.mocap_pos[self._mocap[bin_id]][:2]
            half = (b.inner_size_m[0] / 2 + b.wall_thickness_m, b.inner_size_m[1] / 2 + b.wall_thickness_m)
            self._require_hand_away(spot, half, b.wall_height_m, b.label_vi)

    def place_obstacle(self, xy: tuple[float, float]) -> None:
        r = OBSTACLE_RADIUS_M
        self._require_hand_away(np.asarray(xy), (r, r), OBSTACLE_HEIGHT_M, "chỗ đặt vật cản")
        for s in self.parcels().values():
            w, length, _ = PARCEL_BY_ID[s.id].size_m
            if s.location != "floor" and boxes_touch(np.asarray(xy), 0.0, (r, r), s.pos, s.yaw, (length / 2, w / 2)):
                raise ValueError(f"{s.id} đang nằm ở chỗ đó, không đặt vật cản đè lên được")
        self.data.mocap_pos[self._mocap["obstacle"]] = (*xy, 0.0)
        self.layout_revision += 1

    def clear_obstacle(self) -> None:
        self.data.mocap_pos[self._mocap["obstacle"]] = (0, 0, PARK_Z)
        self.layout_revision += 1

    def remove_bin(self, bin_id: str) -> None:
        self._require_hand_off_bins(bin_id)
        self._park_bin(bin_id)
        self.layout_revision += 1

    def _park_bin(self, bin_id: str) -> None:
        self.missing_bins.add(bin_id)
        self.data.mocap_pos[self._mocap[bin_id]][2] = PARK_Z

    def restore_bin(self, bin_id: str) -> None:
        """Đặt lại khay về chỗ cũ; từ chối nếu có kiện đang nằm đúng chỗ đó."""
        if bin_id not in self.missing_bins:
            return
        b, home = BIN_BY_ID[bin_id], self.data.mocap_pos[self._mocap[bin_id]][:2]
        for s in self.parcels().values():
            if s.location != "floor" and abs(s.pos[0] - home[0]) < b.inner_size_m[0] / 2 + 0.08 and abs(s.pos[1] - home[1]) < b.inner_size_m[1] / 2 + 0.08:
                raise ValueError(f"{s.id} đang nằm ở chỗ của {b.label_vi}, chưa đặt khay lại được")
        self._require_hand_off_bins(bin_id)
        self.missing_bins.discard(bin_id)
        self.data.mocap_pos[self._mocap[bin_id]][2] = 0.0
        self.layout_revision += 1

    def nudge_parcel(self, pid: str, dx: float, dy: float) -> None:
        pos, yaw = self.parcel_pose(pid)
        self._set_parcel_pose(pid, (pos[0] + dx, pos[1] + dy, pos[2] + 0.002), yaw)

    def swap_bins(self, a: str, b: str) -> None:
        """Đổi chỗ hai khay, kiện đang nằm trong khay đi theo khay."""
        ca, cb = self.bin_center(a), self.bin_center(b)
        if ca is None or cb is None:
            raise ValueError("Không thể đổi chỗ khay đang vắng mặt")
        self._require_hand_off_bins(a, b)
        states = self.parcels()
        for bin_id, delta in ((a, cb - ca), (b, ca - cb)):
            for s in states.values():
                if s.location == bin_id:
                    q = self._parcel_q[s.id]
                    self.data.qpos[q : q + 2] += delta
        self.data.mocap_pos[self._mocap[a]][:2] = cb
        self.data.mocap_pos[self._mocap[b]][:2] = ca
        self.layout_revision += 1

    # -- động học nghịch -------------------------------------------------------

    def solve_ik(self, q_seed: np.ndarray, pos: np.ndarray, yaw: float, *, iters: int = 3) -> tuple[np.ndarray, float]:
        """DLS có kéo về tư thế nhà trong không gian null. Bàn kẹp luôn hướng thẳng xuống.

        Trả (q, sai số mét); lệch hướng 0.1 rad được tính như lệch 10 mm.
        """
        m, d = self.model, self._ik_data
        q = np.asarray(q_seed, dtype=np.float64).copy()
        want = _down_rotation(yaw)
        jacp, jacr = self._jacp, self._jacr
        lo, hi = self.joint_range[:, 0] + 0.02, self.joint_range[:, 1] - 0.02
        err_p = err_r = np.zeros(3)
        for i in range(iters + 1):
            d.qpos[self._arm_q] = q
            mujoco.mj_kinematics(m, d)
            err_p = pos - d.site_xpos[self._site]
            cur = d.site_xmat[self._site].reshape(3, 3)
            rel = want @ cur.T
            err_r = 0.5 * np.array([rel[2, 1] - rel[1, 2], rel[0, 2] - rel[2, 0], rel[1, 0] - rel[0, 1]])
            if i == iters:
                break
            mujoco.mj_comPos(m, d)
            mujoco.mj_jacSite(m, d, jacp, jacr, self._site)
            jac = np.vstack([jacp[:, self._arm_v], jacr[:, self._arm_v]])
            e = np.concatenate([err_p, err_r])
            posture = 0.05 * (HOME_QPOS - q)
            dq = posture + jac.T @ np.linalg.solve(jac @ jac.T + _DLS, e - jac @ posture)
            q = np.minimum(np.maximum(q + np.minimum(np.maximum(dq, -0.25), 0.25), lo), hi)
        return q, float(max(np.linalg.norm(err_p), 0.1 * np.linalg.norm(err_r)))

    def rehearse_line(self, q: np.ndarray, a: np.ndarray, yaw_a: float, b: np.ndarray, yaw_b: float) -> tuple[np.ndarray, float, float]:
        """Đi thử đoạn thẳng a → b bằng IK, không động tới thế giới thật. Trả (q cuối, sai số IK lớn nhất, khoảng cách nhỏ nhất từ cánh tay tới vật cản)."""
        n = max(1, math.ceil(max(float(np.linalg.norm(b - a)) / 0.010, abs(yaw_b - yaw_a) / math.radians(3))))
        worst, clearance = 0.0, 0.1
        for i in range(1, n + 1):
            q, err = self.solve_ik(q, a + (b - a) * (i / n), yaw_a + (yaw_b - yaw_a) * (i / n))
            worst = max(worst, err)
            if i % 4 == 0 or i == n:
                clearance = min(clearance, self.arm_to_obstacle(q))
        return q, worst, clearance

    def arm_to_obstacle(self, q: np.ndarray) -> float:
        """Khoảng cách (mét, tối đa 0.1) từ cánh tay, không kể bàn kẹp, tới vật cản nếu các khớp ở `q`."""
        m, d = self.model, self._ik_data
        if self.obstacle_xy() is None:
            return 0.1
        d.qpos[self._arm_q] = q
        d.mocap_pos[:] = self.data.mocap_pos
        mujoco.mj_kinematics(m, d)
        return min(mujoco.mj_geomDistance(m, d, g, self._obstacle_geom, 0.1, None) for g in self._arm_geoms)


def _down_rotation(yaw: float) -> np.ndarray:
    """Trục kẹp (x của site) vuông góc với cạnh dài kiện; z của site chúi xuống."""
    c, s = math.cos(yaw), math.sin(yaw)
    along, across = np.array([c, s, 0.0]), np.array([-s, c, 0.0])
    return np.column_stack([across, along, [0.0, 0.0, -1.0]])


def _site_yaw(xmat: np.ndarray) -> float:
    r = xmat.reshape(3, 3)
    return math.atan2(r[1, 1], r[0, 1])


def _footprints_overlap(pa: np.ndarray, sa: tuple[float, float, float], pb: np.ndarray, sb: tuple[float, float, float]) -> bool:
    return abs(pa[0] - pb[0]) < (sa[1] + sb[1]) / 2 * 0.9 and abs(pa[1] - pb[1]) < (sa[0] + sb[0]) / 2 * 0.9


# ----------------------------------------------------------------------------
# Render trên luồng riêng
# ----------------------------------------------------------------------------

LedState = Literal["idle", "running", "alert"]


class SceneRenderer:
    """Vẽ một `ParcelWorld(visual=True)` trên một luồng GL duy nhất, từ bản sao trạng thái."""

    def __init__(self, world: ParcelWorld, width: int = VIEW.width, height: int = VIEW.height) -> None:
        if not world.visual:
            raise ValueError("SceneRenderer cần ParcelWorld(visual=True)")
        self._world = world
        self._size = (height, width)
        self._data = mujoco.MjData(world.model)
        self._copy_lock = threading.Lock()
        self._gl = ThreadPoolExecutor(max_workers=1, thread_name_prefix="parcel-gl")
        self._renderer: mujoco.Renderer | None = None
        self._option = mujoco.MjvOption()
        self._option.geomgroup[:] = (0, 1, 1, 0, 0, 0)
        self._option.sitegroup[:] = 0
        self._person = world.model.body_mocapid[world._bid("person")]
        self.publish()

    def publish(self) -> None:
        """Luồng vật lý gọi: chép trạng thái mới nhất (vài micro giây)."""
        src = self._world.data
        with self._copy_lock:
            self._data.qpos[:] = src.qpos
            self._data.mocap_pos[:] = src.mocap_pos
            self._data.mocap_quat[:] = src.mocap_quat

    def render(self, camera: str, *, led: LedState = "idle", human: bool = False) -> np.ndarray:
        return self._gl.submit(self._draw, camera, led, human).result(timeout=20.0)

    def _draw(self, camera: str, led: LedState, human: bool) -> np.ndarray:
        m = self._world.model
        if self._renderer is None:
            self._renderer = mujoco.Renderer(m, height=self._size[0], width=self._size[1])
        self._paint_status(m, led, human)
        with self._copy_lock:
            self._data.mocap_pos[self._person][2] = FLOOR_Z if human else PARK_Z
            mujoco.mj_kinematics(m, self._data)
            mujoco.mj_comPos(m, self._data)
            mujoco.mj_camlight(m, self._data)
        self._renderer.update_scene(self._data, camera=f"panda_{camera}" if camera == WRIST_CAMERA_ID else camera, scene_option=self._option)
        return self._renderer.render().copy()

    @staticmethod
    def _paint_status(m: Any, led: LedState, human: bool) -> None:
        def paint(mat: str, color: RGB, emission: float, alpha: float = 1.0) -> None:
            i = m.material(mat).id
            m.mat_rgba[i] = (*(c / 255 for c in color), alpha)
            m.mat_emission[i] = emission

        led_color = {"idle": LOOK.led_idle, "running": LOOK.led_running, "alert": LOOK.led_alert}[led]
        paint("m_led", tuple(int(c * 0.62) for c in led_color), 0.75)  # type: ignore[arg-type]
        zone: RGB = (244, 63, 63) if human else (250, 204, 21)
        paint("m_zone", zone, 0.8 if human else 0.35)
        paint("m_zone_fill", zone, 0.2 if human else 0.0, 0.34 if human else 0.14)
        lit = {"idle": "m_tower_green", "running": "m_tower_amber", "alert": "m_tower_red"}[led]
        for mat, on, off in (
            ("m_tower_green", (52, 211, 153), (30, 86, 62)),
            ("m_tower_amber", (251, 191, 36), (96, 74, 24)),
            ("m_tower_red", (248, 62, 62), (96, 34, 34)),
        ):
            paint(mat, tuple(int(c * 0.7) for c in on) if mat == lit else off, 0.9 if mat == lit else 0.05)  # type: ignore[arg-type]

    def close(self) -> None:
        def _shutdown() -> None:
            if self._renderer is not None:
                self._renderer.close()
                self._renderer = None

        self._gl.submit(_shutdown).result(timeout=10.0)
        self._gl.shutdown(wait=True)
