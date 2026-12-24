"""Tầng 4 — Physics Envelope: CHỈ định luật vật lý và an toàn cứng, không có luật nghiệp vụ.

`PhysicsEnvelope.check(action) -> EnvelopeVerdict`. Được phép thì kèm `certified` (lệnh đã kẹp trần, đã có
điểm gắp, điểm đặt, độ cao băng qua); bộ thực thi chỉ nhận lệnh đã `certified`.
"""

from __future__ import annotations

import math
import threading
import time
from dataclasses import dataclass, field, replace

import numpy as np

from .config import (
    BIN_BY_ID,
    GRIP_FORCE_N,
    GRIPPER_MAX_OPENING_M,
    LIMITS,
    LOOK,
    PARCEL_BY_ID,
    SPEED_MPS,
    max_drop_m,
)
from .controller_tools import PICKUP_ZONE, MoveEef, PickAndPlace
from .geometry import boxes_touch, from_frame, in_frame, wrap_half_turn
from .panda_env import BIN_FLOOR_M, FINGER_TIP_BELOW_GRIP, HAND_HALF_M, OBSTACLE_HEIGHT_M, OBSTACLE_RADIUS_M, ParcelState, ParcelWorld
from .schemas import ClampEvent

# Hình học bàn kẹp Panda, đo từ mesh va chạm của robosuite (mét, so với điểm kẹp).
HAND_BOTTOM_ABOVE_GRIP = 0.031
HAND_HALF_DEPTH, HAND_HALF_WIDTH = HAND_HALF_M
FINGER_THICKNESS = 0.0265
FINGER_HALF_DEPTH = 0.011
MIN_PAD_OVERLAP = 0.005  # điểm kẹp phải thấp hơn đỉnh kiện ít nhất bấy nhiêu để đệm ngón bám được
OPENING_SLACK = 0.010  # mỗi ngón hé thêm bấy nhiêu khi gắp/nhả cạnh vật khác

TRANSIT_Z = 0.240
MOVE_CRUISE_Z = 0.200
NEAR_BASE_M, NEAR_BASE_CRUISE_Z = 0.320, 0.300  # lướt sát chân đế thì phải bay cao, thấp hơn là tay không gập vào nổi
CORRIDOR_HALF_M = math.hypot(*HAND_HALF_M) + 0.012  # nửa bề rộng quét khi băng ngang; bàn kẹp có thể đang xoay
CLEARANCE = 0.003  # khe hở tối thiểu giữa ngón hoặc kiện đang giữ và vật bên dưới
MAX_STACK_TOP_M = 0.150
IK_TOLERANCE_M = 0.0005  # đường đi được thường lệch dưới 0.01 mm; lệch hơn thế này là tay sắp duỗi hết tầm hoặc hết hành trình khớp
ARM_CLEARANCE_M = 0.020
WRIST_LOWEST = math.radians(-110)  # đo được -117°..+207° so với phương vị điểm đặt; quá nữa là khớp 7 hết hành trình
DROP_TOLERANCE_M = 0.002  # sai số điều khiển cho phép quanh độ cao thả đã chứng nhận


# ---------------------------------------------------------------------------
# Tín hiệu an toàn không khoá
# ---------------------------------------------------------------------------


class SafetySignals:
    """E-Stop chốt và cờ người trong vùng. `trigger_estop()` không chờ bất kỳ khoá nào.

    `estop_count` chỉ tăng. Việc nào bắt đầu ở số đếm cũ thì phải dừng hẳn, kể cả khi E-Stop đã được gỡ:
    gỡ E-Stop chỉ cho phép ra lệnh MỚI, không cho robot tự chạy tiếp lệnh cũ.
    """

    def __init__(self) -> None:
        self._estop = threading.Event()
        self._human = threading.Event()
        self.estop_reason = ""
        self.estop_at = 0.0
        self.estop_count = 0

    @property
    def estop_active(self) -> bool:
        return self._estop.is_set()

    @property
    def human_present(self) -> bool:
        return self._human.is_set()

    def trigger_estop(self, reason: str) -> None:
        fresh = not self._estop.is_set()
        self._estop.set()
        if fresh:
            self.estop_at, self.estop_reason = time.perf_counter(), reason
        self.estop_count += 1

    def clear_estop(self) -> None:
        self._estop.clear()

    def set_human(self, present: bool) -> None:
        (self._human.set if present else self._human.clear)()


# ---------------------------------------------------------------------------
# Lệnh đã chứng nhận
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class GraspPose:
    xy: tuple[float, float]
    z: float
    yaw: float
    limited_by: str | None  # vật buộc bàn kẹp phải dừng cao hơn


@dataclass(frozen=True)
class PlacePose:
    xy: tuple[float, float]  # điểm kẹp phải tới đây để tâm kiện nằm vào `parcel_xy`
    parcel_xy: tuple[float, float]
    yaw: float
    support_z: float  # mặt đỡ đáy kiện
    min_grip_z: float  # bàn kẹp không được thấp hơn để khỏi chạm thành khay


@dataclass(frozen=True)
class _Leg:
    pos: tuple[float, float, float]
    yaw: float
    what: str  # nơi đang đi tới, để nêu trong lý do từ chối


def _legs_to_place(place: PlacePose, transit_z: float, what: str) -> list[_Leg]:
    return [_Leg((*place.xy, z), place.yaw, what) for z in (transit_z, max(place.min_grip_z, place.support_z + 0.02))]


@dataclass(frozen=True)
class CertifiedPickAndPlace:
    parcel_id: str
    target_id: str
    grip_force_n: float
    speed_mps: float
    approach_height_m: float
    release_height_m: float
    transit_z: float
    place: PlacePose
    yaw_offset: float
    already_held: bool


@dataclass(frozen=True)
class CertifiedMove:
    position: tuple[float, float, float]
    cruise_z: float  # độ cao băng ngang đã tránh mọi vật trên đường
    yaw: float
    gripper_open: bool
    grip_force_n: float
    speed_mps: float


@dataclass
class EnvelopeVerdict:
    allowed: bool
    reject_code: str = ""
    message_vi: str = ""
    blocked_by: str | None = None
    clamps: list[ClampEvent] = field(default_factory=list)
    certified: CertifiedPickAndPlace | CertifiedMove | None = None


class _Reject(Exception):
    def __init__(self, code: str, message_vi: str, blocked_by: str | None = None) -> None:
        super().__init__(message_vi)
        self.code, self.message_vi, self.blocked_by = code, message_vi, blocked_by


# ---------------------------------------------------------------------------
# Envelope
# ---------------------------------------------------------------------------


class PhysicsEnvelope:
    def __init__(self, world: ParcelWorld, signals: SafetySignals) -> None:
        self._world, self._signals = world, signals

    def check(self, action: PickAndPlace | MoveEef) -> EnvelopeVerdict:
        clamps: list[ClampEvent] = []
        try:
            if self._signals.estop_active:
                raise _Reject("ESTOP_ACTIVE", "E-Stop đang chốt. Chỉ người vận hành mới gỡ được.")
            certified = self._certify_pick(action, clamps) if isinstance(action, PickAndPlace) else self._certify_move(action, clamps)
        except _Reject as r:
            return EnvelopeVerdict(False, r.code, r.message_vi, r.blocked_by, clamps)
        return EnvelopeVerdict(True, clamps=clamps, certified=certified)

    def recheck(self, c: CertifiedPickAndPlace) -> EnvelopeVerdict:
        """Robot đang giữ kiện: chứng nhận lại chỗ đặt và độ cao băng qua trên cảnh hiện tại."""
        world, states = self._world, self._world.parcels()
        try:
            place = find_place(world, c.parcel_id, c.target_id, c.yaw_offset, states)
            if place is None:
                raise _Reject("TARGET_CHANGED", f"{c.target_id} đã bị dời đi hoặc hết chỗ trong lúc robot đang giữ {c.parcel_id}.")
            here = world.eef_pos()[:2]
            transit = self._transit_z(here, place, PARCEL_BY_ID[c.parcel_id].size_m[2], c.parcel_id, states)
            self._rehearse(transit, _legs_to_place(place, transit, c.target_id))
        except _Reject as r:
            return EnvelopeVerdict(False, r.code, r.message_vi, r.blocked_by)
        return EnvelopeVerdict(True, certified=replace(c, place=place, transit_z=transit))

    def aim(self, c: CertifiedPickAndPlace) -> CertifiedPickAndPlace:
        """Ngắm lại ngay trước khi hạ: kiện có thể đã trượt vài mm trong tay từ lúc kẹp."""
        world, states = self._world, self._world.parcels()
        hand = _hand_over(world, states[c.parcel_id], c.place.parcel_xy, c.place.yaw)
        floor, _ = hand_floor(world, hand, c.place.yaw, states, c.parcel_id)
        return replace(c, place=replace(c.place, xy=hand, min_grip_z=max(c.place.min_grip_z, floor)))

    # -- pick_and_place ------------------------------------------------------------

    def _certify_pick(self, a: PickAndPlace, clamps: list[ClampEvent]) -> CertifiedPickAndPlace:
        lim, world = LIMITS, self._world
        if a.parcel_id not in PARCEL_BY_ID:
            raise _Reject("UNKNOWN_PARCEL", f"Không có kiện '{a.parcel_id}'. Các kiện trong cảnh: {', '.join(PARCEL_BY_ID)}.")
        if a.target_bin_id != PICKUP_ZONE:
            if a.target_bin_id not in BIN_BY_ID:
                raise _Reject("UNKNOWN_BIN", f"Không có khay '{a.target_bin_id}'. Các khay: {', '.join(BIN_BY_ID)}.")
            if world.bin_center(a.target_bin_id) is None:
                raise _Reject("BIN_NOT_PRESENT", f"{BIN_BY_ID[a.target_bin_id].label_vi} ({a.target_bin_id}) hiện không có trên bàn. Hệ thống không tự đổi sang khay khác.")

        states = world.parcels()
        parcel, spec = states[a.parcel_id], PARCEL_BY_ID[a.parcel_id]
        held = next((s.id for s in states.values() if s.location == "gripper"), None)
        if held is not None and held != a.parcel_id:
            raise _Reject("GRIPPER_OCCUPIED", f"Gripper đang giữ {held}. Đặt {held} xuống trước.", held)
        if held is None:
            self._require_graspable(parcel, states)

        force = GRIP_FORCE_N[a.grip_mode]
        ceiling = min(lim.max_grip_force_n, lim.crush_margin * spec.crush_force_n)
        if force > ceiling:
            clamps.append(ClampEvent(field="grip_mode", requested=force, applied=round(ceiling, 2),
                                     reason_vi=f"{a.parcel_id} chỉ chịu được {spec.crush_force_n:.0f} N"))
            force = ceiling
        speed = min(SPEED_MPS[a.speed], lim.max_speed_mps)
        approach = self._clamp("approach_height_m", a.approach_height_m, *lim.approach_height_range_m, clamps, "khoảng tiếp cận an toàn")
        release = self._clamp("place_height_m", a.place_height_m, 0.002, max_drop_m(a.parcel_id), clamps,
                              f"rơi cao hơn thì lực chạm có thể quá sức chịu của {a.parcel_id} ({spec.crush_force_n:.0f} N)")
        yaw_offset = math.radians(self._clamp("yaw_deg", a.yaw_deg, -90.0, 90.0, clamps, "góc xoay cổ tay"))

        place, yaw_offset = self._place_with_yaw(a, yaw_offset, clamps, states)
        transit = self._transit_z(parcel.pos[:2], place, spec.size_m[2], a.parcel_id, states)
        legs: list[_Leg] = []
        if held is None:
            grasp = grasp_pose(world, parcel)
            transit = max(transit, grasp.z + 0.05, self._height_over(world.eef_pos(), grasp.xy, FINGER_TIP_BELOW_GRIP + 0.02, None, states))
            if hand_hits_obstacle(world, grasp.xy, grasp.yaw):
                raise _Reject("PATH_BLOCKED", f"Vật cản đứng ngay chỗ bàn kẹp cần hạ xuống để gắp {a.parcel_id}. Cần dời vật cản.")
            legs = [_Leg((*grasp.xy, z), grasp.yaw, a.parcel_id) for z in (transit, grasp.z, transit)]
        self._rehearse(transit, legs + _legs_to_place(place, transit, a.target_bin_id))
        return CertifiedPickAndPlace(a.parcel_id, a.target_bin_id, force, speed, approach, release, transit, place, yaw_offset, held is not None)

    def _require_graspable(self, s: ParcelState, states: dict[str, ParcelState]) -> None:
        if s.location == "floor":
            raise _Reject("OUT_OF_REACH", f"{s.id} đã rơi xuống sàn, robot không với tới. Cần người nhặt lại.")
        if s.covered_by is not None:
            raise _Reject("PARCEL_COVERED", f"{s.covered_by} đang đè lên {s.id}. Dời {s.covered_by} ra chỗ khác (ví dụ {PICKUP_ZONE}) trước.", s.covered_by)
        if not s.upright:
            raise _Reject("PARCEL_TIPPED", f"{s.id} đang bị nghiêng/lật nên gripper không kẹp thẳng được. Cần người chỉnh lại.")
        grasp = grasp_pose(self._world, s)
        if grasp.z > s.pos[2] + PARCEL_BY_ID[s.id].size_m[2] / 2 - MIN_PAD_OVERLAP:
            raise _Reject("GRASP_BLOCKED", f"{grasp.limited_by or 'Vật bên cạnh'} quá cao và nằm sát {s.id} nên thân bàn kẹp không hạ xuống được. Dời nó trước.", grasp.limited_by)
        need = PARCEL_BY_ID[s.id].size_m[0] / 2 + FINGER_THICKNESS + 0.004
        for other in states.values():
            if other.id == s.id or other.location == "floor":
                continue
            along, across = in_frame(other.pos[:2] - s.pos[:2], grasp.yaw)
            size = PARCEL_BY_ID[other.id].size_m
            above_finger_tip = other.pos[2] + size[2] / 2 > grasp.z - FINGER_TIP_BELOW_GRIP
            if above_finger_tip and abs(across) < need + size[0] / 2 and abs(along) < FINGER_HALF_DEPTH + size[1] / 2:
                raise _Reject("GRASP_BLOCKED", f"{other.id} nằm sát {s.id} nên ngón kẹp không lọt vào. Dời {other.id} trước.", other.id)

    def _place_with_yaw(self, a: PickAndPlace, yaw_offset: float, clamps: list[ClampEvent], states: dict[str, ParcelState]) -> tuple[PlacePose, float]:
        place = find_place(self._world, a.parcel_id, a.target_bin_id, yaw_offset, states)
        if place is None and abs(yaw_offset) > 1e-3:
            place = find_place(self._world, a.parcel_id, a.target_bin_id, 0.0, states)
            if place is not None:
                clamps.append(ClampEvent(field="yaw_deg", requested=a.yaw_deg, applied=0.0, reason_vi="Góc này không đủ chỗ trong khay"))
                yaw_offset = 0.0
        if place is None:
            raise _Reject("NO_SPACE", f"{a.target_bin_id} không còn chỗ đặt {a.parcel_id} an toàn (kể cả xếp chồng dưới {MAX_STACK_TOP_M * 100:.0f} cm).")
        return place, yaw_offset

    def _transit_z(self, start: np.ndarray, place: PlacePose, height: float, pid: str, states: dict[str, ParcelState]) -> float:
        return max(TRANSIT_Z, place.support_z + height + 0.08, self._height_over(start, place.xy, height + 0.035, pid, states))

    def _height_over(self, a: np.ndarray, b: tuple[float, float], hang: float, held: str | None, states: dict[str, ParcelState]) -> float:
        """Điểm kẹp phải cao bao nhiêu để thứ treo bên dưới (`hang`) băng qua mọi vật trên hành lang a → b."""
        p, q = np.asarray(a, dtype=float)[:2], np.asarray(b, dtype=float)
        along = q - p
        nearest_to_base = p + along * float(np.clip(-(p @ along) / max(float(along @ along), 1e-9), 0.0, 1.0))
        low = NEAR_BASE_CRUISE_Z if np.linalg.norm(nearest_to_base) < NEAR_BASE_M and np.linalg.norm(along) > 0.01 else 0.0
        half = (float(np.linalg.norm(along)) / 2 + CORRIDOR_HALF_M, CORRIDOR_HALF_M)
        top, _ = _tallest_under(_solids(self._world, states, held), (p + q) / 2, math.atan2(along[1], along[0]), half)
        if top + hang > LIMITS.ws_max_m[2]:
            raise _Reject("PATH_BLOCKED", "Vật trên đường quá cao để băng qua trong vùng làm việc.")
        return max(top + hang, low)

    def _rehearse(self, cruise_z: float, legs: list[_Leg]) -> None:
        """Đi thử bằng IK đúng đường bộ thực thi sẽ đi, từ tư thế khớp hiện tại: nhấc tới `cruise_z` rồi qua từng chặng."""
        lo, hi, world = LIMITS.ws_min_m, LIMITS.ws_max_m, self._world
        q, here, yaw = world.arm_qpos(), world.eef_pos(), world.eef_yaw()
        first = _Leg((float(here[0]), float(here[1]), max(cruise_z, float(here[2]))), yaw, legs[0].what)
        for leg in (first, *legs):
            if leg is not first and not all(lo[i] <= leg.pos[i] <= hi[i] for i in range(3)):
                raise _Reject("OUT_OF_REACH", f"{leg.what} nằm ngoài vùng làm việc của robot.")
            there = np.asarray(leg.pos, dtype=float)
            q, err, clearance = world.rehearse_line(q, here, yaw, there, leg.yaw)
            if err > IK_TOLERANCE_M:
                raise _Reject("OUT_OF_REACH", f"Panda không đưa tay tới {leg.what} được (lệch {err * 1000:.1f} mm trên đường đi).")
            if clearance < ARM_CLEARANCE_M:
                raise _Reject("PATH_BLOCKED", f"Cánh tay sẽ chạm vật cản trên đường tới {leg.what}. Cần dời vật cản hoặc đổi góc xoay cổ tay.", "obstacle")
            here, yaw = there, leg.yaw

    # -- move_eef ------------------------------------------------------------------

    def _certify_move(self, a: MoveEef, clamps: list[ClampEvent]) -> CertifiedMove:
        lim, world, states = LIMITS, self._world, self._world.parcels()
        pos = [float(np.clip(v, lim.ws_min_m[i], lim.ws_max_m[i])) for i, v in enumerate((a.x, a.y, a.z))]
        reach = math.hypot(pos[0], pos[1])
        if reach > lim.max_reach_xy_m:  # góc của hộp vùng làm việc xa hơn tầm với thật của Panda
            pos[0], pos[1] = pos[0] * lim.max_reach_xy_m / reach, pos[1] * lim.max_reach_xy_m / reach
        for name, asked, safe in zip("xyz", (a.x, a.y, a.z), pos):
            if abs(asked - safe) > 1e-9:
                clamps.append(ClampEvent(field=name, requested=round(asked, 4), applied=round(safe, 4), reason_vi="Kẹp về vùng làm việc khả dụng của Panda"))
        yaw = _wrist_yaw(pos, math.radians(self._clamp("yaw_deg", a.yaw_deg, -90.0, 90.0, clamps, "góc xoay cổ tay")))
        held = world.held_parcel()
        eef, solids = world.eef_pos(), _solids(world, states, held)
        below_grip, load = FINGER_TIP_BELOW_GRIP, None
        if held is not None:
            w, length, h = PARCEL_BY_ID[held].size_m
            below_grip = max(below_grip, float(eef[2] - (states[held].pos[2] - h / 2)))
            load = Solid(held, np.asarray(pos[:2]) + from_frame(*_off_centre(world, states[held]), yaw),
                         yaw + wrap_half_turn(states[held].yaw - world.eef_yaw()), (length / 2, w / 2), 0.0)
        between = None if held or a.gripper_open else _parcel_between_fingers(pos[:2], yaw, world.gripper_opening(), states)

        lowest, blocker = self._lowest_grip_z(pos[:2], yaw, load, between, a.gripper_open, below_grip, solids, states)
        if lowest > pos[2] + 1e-6:
            clamps.append(ClampEvent(field="z", requested=round(pos[2], 4), applied=round(lowest, 4), reason_vi=f"Không đè lên {blocker}"))
            pos[2] = lowest

        opened = a.gripper_open
        if load is not None and opened:
            refusal = self._why_not_release(load, pos[2] - below_grip, solids)
            if refusal:
                clamps.append(ClampEvent(field="gripper_open", requested="true", applied="false", reason_vi=refusal))
                opened = False
        squeezed = held or between
        force = GRIP_FORCE_N["standard"]
        if squeezed:
            force = min(force, lim.crush_margin * PARCEL_BY_ID[squeezed].crush_force_n)
        cruise = max(MOVE_CRUISE_Z, pos[2], self._height_over(eef, (pos[0], pos[1]), below_grip + 0.02, held, states))
        self._rehearse(cruise, [_Leg((pos[0], pos[1], z), yaw, "điểm yêu cầu") for z in (cruise, pos[2])])
        return CertifiedMove((pos[0], pos[1], pos[2]), cruise, yaw, opened, force, min(SPEED_MPS["normal"], lim.max_speed_mps))

    def _lowest_grip_z(
        self, xy: list[float], yaw: float, load: Solid | None, between: str | None, opening: bool, below_grip: float, solids: list[Solid], states: dict[str, ParcelState],
    ) -> tuple[float, str]:
        """Điểm kẹp thấp nhất tại đây mà thân bàn kẹp, hai ngón (cả khi mở/khép) và kiện đang giữ không đè lên vật nào."""
        world, here = self._world, np.asarray(xy, dtype=float)
        options = [(FINGER_TIP_BELOW_GRIP + CLEARANCE, "mặt bàn")]
        hand_z, by = hand_floor(world, (here[0], here[1]), yaw, states, load.id if load else None)
        options.append((hand_z, _name_vi(by)))
        if hand_hits_obstacle(world, (here[0], here[1]), yaw):
            options.append((OBSTACLE_HEIGHT_M + 0.005, "vật cản"))
        now = world.gripper_opening()
        ends = (now, GRIPPER_MAX_OPENING_M) if load and opening else (GRIPPER_MAX_OPENING_M,) if opening else (now,) if load else (0.0, now)
        inner, outer = min(ends) / 2, max(ends) / 2 + FINGER_THICKNESS
        others = [s for s in solids if s.id != between]
        for side in (-1.0, 1.0):
            center = here + side * (inner + outer) / 2 * np.array([-math.sin(yaw), math.cos(yaw)])
            top, by = _tallest_under(others, center, yaw, (FINGER_HALF_DEPTH + CLEARANCE, (outer - inner) / 2 + 0.002))
            options.append((top + FINGER_TIP_BELOW_GRIP + CLEARANCE, _name_vi(by)))
        if load is not None:
            top, by = _tallest_under(others, load.center, load.yaw, (load.half[0] + 0.002, load.half[1] + 0.002))
            options.append((top + below_grip + CLEARANCE / 3, _name_vi(by)))
        return max(options, key=lambda o: o[0])

    @staticmethod
    def _why_not_release(load: Solid, bottom_z: float, solids: list[Solid]) -> str:
        """Chuỗi rỗng nếu mở gripper ở đây thì kiện nằm xuống êm trên mặt bàn hoặc đáy khay."""
        top, by = _tallest_under(solids, load.center, load.yaw, load.half)
        if top > BIN_FLOOR_M:
            return f"Nhả ở đây {load.id} sẽ gác lên {_name_vi(by)} rồi đổ. Muốn xếp chồng thì dùng pick_and_place"
        drop, safe = bottom_z - top, max_drop_m(load.id)
        return f"Nhả ở đây {load.id} sẽ rơi {drop * 100:.0f} cm, quá mức {safe * 1000:.0f} mm" if drop > safe + DROP_TOLERANCE_M else ""

    @staticmethod
    def _clamp(name: str, value: float, lo: float, hi: float, clamps: list[ClampEvent], reason: str) -> float:
        safe = min(max(value, lo), hi)
        if safe != value:
            clamps.append(ClampEvent(field=name, requested=round(value, 4), applied=round(safe, 4), reason_vi=f"Kẹp về {reason} [{lo}, {hi}]"))
        return safe


# ---------------------------------------------------------------------------
# Hình học gắp/đặt (chỉ đọc trạng thái cảnh)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Solid:
    """Một hộp đứng yên trên bàn, nhìn từ trên xuống."""

    id: str
    center: np.ndarray
    yaw: float
    half: tuple[float, float]  # (nửa dọc, nửa ngang)
    top: float


def _solids(world: ParcelWorld, states: dict[str, ParcelState], held: str | None) -> list[Solid]:
    """Mọi thứ có thể va phải: đáy và từng thành khay, kiện (trừ kiện đang giữ), vật cản."""
    out = []
    for bin_id, b in BIN_BY_ID.items():
        c = world.bin_center(bin_id)
        if c is None:
            continue
        hx, hy, t = b.inner_size_m[0] / 2, b.inner_size_m[1] / 2, b.wall_thickness_m
        out.append(Solid(bin_id, c, 0.0, (hx, hy), BIN_FLOOR_M))
        for side in (-1, 1):
            out.append(Solid(bin_id, c + (side * (hx + t / 2), 0.0), 0.0, (t / 2, hy + t), b.wall_height_m))
            out.append(Solid(bin_id, c + (0.0, side * (hy + t / 2)), 0.0, (hx + t, t / 2), b.wall_height_m))
    for s in states.values():
        w, length, h = PARCEL_BY_ID[s.id].size_m
        if s.id != held and s.location not in ("gripper", "floor"):
            out.append(Solid(s.id, s.pos[:2], s.yaw, (length / 2, w / 2), float(s.pos[2]) + h / 2))
    obstacle = world.obstacle_xy()
    if obstacle is not None:
        out.append(Solid("obstacle", obstacle, 0.0, (OBSTACLE_RADIUS_M, OBSTACLE_RADIUS_M), OBSTACLE_HEIGHT_M))
    return out


def _tallest_under(solids: list[Solid], xy: np.ndarray, yaw: float, half: tuple[float, float]) -> tuple[float, str | None]:
    """(đỉnh cao nhất nằm dưới hộp này, tên vật đó); mặt bàn trống là (0, None)."""
    return max(((s.top, s.id) for s in solids if boxes_touch(xy, yaw, half, s.center, s.yaw, s.half)), default=(0.0, None))


def _parcel_between_fingers(xy: list[float], yaw: float, opening: float, states: dict[str, ParcelState]) -> str | None:
    """Kiện nằm gọn giữa hai ngón và thẳng hướng: khép ngón lúc này là gắp, không phải đè."""
    for s in states.values():
        along, across = in_frame(s.pos[:2] - np.asarray(xy), yaw)
        width, turn = PARCEL_BY_ID[s.id].size_m[0], abs(wrap_half_turn(s.yaw - yaw))
        reach = width / 2 + (FINGER_HALF_DEPTH + abs(along)) * math.sin(turn) + CLEARANCE  # mép kiện lệch góc lấn vào chỗ ngón
        fits = abs(across) + reach < opening / 2 and abs(along) < 0.02 and turn < math.radians(8)
        if fits and s.upright and s.covered_by is None and s.location != "floor":
            return s.id
    return None


def _name_vi(solid_id: str | None) -> str:
    return "mặt bàn" if solid_id is None else "vật cản" if solid_id == "obstacle" else BIN_BY_ID[solid_id].label_vi if solid_id in BIN_BY_ID else solid_id


def hand_hits_obstacle(world: ParcelWorld, xy: tuple[float, float], yaw: float) -> bool:
    obstacle = world.obstacle_xy()
    if obstacle is None:
        return False
    along, across = in_frame(obstacle - np.asarray(xy), yaw)
    r = OBSTACLE_RADIUS_M + 0.012
    return abs(along) < HAND_HALF_DEPTH + r and abs(across) < HAND_HALF_WIDTH + r


def hand_floor(world: ParcelWorld, xy: tuple[float, float], yaw: float, states: dict[str, ParcelState], ignore: str | None) -> tuple[float, str | None]:
    """Điểm kẹp thấp nhất để THÂN bàn kẹp không chạm thành khay hay kiện lân cận, kèm tên vật giới hạn."""
    hand = (HAND_HALF_DEPTH + 0.004, HAND_HALF_WIDTH + 0.004)
    here = np.asarray(xy)
    tallest, by = 0.0, None
    for bin_id, b in BIN_BY_ID.items():
        c = world.bin_center(bin_id)
        half = (b.inner_size_m[0] / 2 + b.wall_thickness_m, b.inner_size_m[1] / 2 + b.wall_thickness_m)
        if c is not None and b.wall_height_m > tallest and boxes_touch(here, yaw, hand, c, 0.0, half):
            tallest, by = b.wall_height_m, bin_id
    for s in states.values():
        w, length, h = PARCEL_BY_ID[s.id].size_m
        top = float(s.pos[2]) + h / 2
        if s.id != ignore and s.location != "gripper" and top > tallest and boxes_touch(here, yaw, hand, s.pos, s.yaw, (length / 2, w / 2)):
            tallest, by = top, s.id
    return (tallest + 0.005 - HAND_BOTTOM_ABOVE_GRIP, by) if by else (0.0, None)


def _wrist_yaw(xy: tuple[float, float] | list[float], yaw: float) -> float:
    """Kiện và bàn kẹp đối xứng 180°: góc nào khớp 7 không xoay tới thì dùng góc tương đương."""
    return yaw + math.pi if yaw - math.atan2(xy[1], xy[0]) < WRIST_LOWEST else yaw


def _off_centre(world: ParcelWorld, s: ParcelState) -> tuple[float, float]:
    """Tâm kiện đang giữ lệch khỏi điểm kẹp bao nhiêu, theo (dọc, ngang) của bàn kẹp."""
    return in_frame(s.pos[:2] - world.eef_pos()[:2], world.eef_yaw())


def _hand_over(world: ParcelWorld, s: ParcelState, parcel_xy: tuple[float, float], yaw: float) -> tuple[float, float]:
    """Điểm kẹp phải ở đâu để tâm kiện nằm đúng `parcel_xy`. Chưa kẹp thì coi như sẽ kẹp đúng tâm."""
    if s.location != "gripper":
        return parcel_xy
    shift = from_frame(*_off_centre(world, s), yaw)
    return float(parcel_xy[0] - shift[0]), float(parcel_xy[1] - shift[1])


def grasp_pose(world: ParcelWorld, s: ParcelState) -> GraspPose:
    h = PARCEL_BY_ID[s.id].size_m[2]
    bottom, top = float(s.pos[2]) - h / 2, float(s.pos[2]) + h / 2
    xy = (float(s.pos[0]), float(s.pos[1]))
    floor, by = hand_floor(world, xy, s.yaw, world.parcels(), s.id)
    ideal = max(float(s.pos[2]), top - HAND_BOTTOM_ABOVE_GRIP + 0.005, bottom + FINGER_TIP_BELOW_GRIP + 0.003)
    return GraspPose(xy, max(ideal, floor), _wrist_yaw(xy, s.yaw), by if floor > ideal else None)


def find_place(world: ParcelWorld, pid: str, target: str, yaw: float, states: dict[str, ParcelState]) -> PlacePose | None:
    """Tìm chỗ trống cho kiện trong khay (hoặc vùng gắp), chừa khe cho hai ngón; hết chỗ thì xếp chồng nếu vững."""
    w, length, h = PARCEL_BY_ID[pid].size_m
    if target == PICKUP_ZONE:
        center, inner = np.asarray(LOOK.pick_mat_center_xy), LOOK.pick_mat_size_m
        base_z, in_bin = 0.0, False
    else:
        c = world.bin_center(target)
        if c is None:
            return None
        center, inner = c, BIN_BY_ID[target].inner_size_m
        base_z, in_bin = BIN_FLOOR_M, True
    cy, sy = abs(math.cos(yaw)), abs(math.sin(yaw))
    finger = min(FINGER_THICKNESS + OPENING_SLACK, FINGER_THICKNESS + (GRIPPER_MAX_OPENING_M - w) / 2)
    # nửa kích thước hộp bao (kiện + ngón kẹp) theo trục x, y của khay
    half_x = cy * length / 2 + sy * (w / 2 + finger) + 0.004
    half_y = sy * length / 2 + cy * (w / 2 + finger) + 0.004
    free_x, free_y = inner[0] / 2 - half_x, inner[1] / 2 - half_y
    if free_x < 0 or free_y < 0:
        return None
    others = [s for s in states.values() if s.id != pid and s.location not in ("floor", "gripper")
              and abs(s.pos[0] - center[0]) < inner[0] / 2 + 0.07 and abs(s.pos[1] - center[1]) < inner[1] / 2 + 0.07]
    lowest_grip = max(h / 2, h - HAND_BOTTOM_ABOVE_GRIP + 0.005)  # điểm kẹp thường cao hơn đáy kiện bấy nhiêu

    def pose_if_droppable(xy: tuple[float, float], angle: float, support: float) -> PlacePose | None:
        angle = _wrist_yaw(xy, angle)
        hand = _hand_over(world, states[pid], xy, angle)
        if hand_hits_obstacle(world, hand, angle):
            return None
        floor, _ = hand_floor(world, hand, angle, states, pid)
        drop = floor - lowest_grip - support
        return PlacePose(hand, xy, angle, support, floor) if drop <= max_drop_m(pid) else None

    best: tuple[float, PlacePose] | None = None
    for gx in np.linspace(-free_x, free_x, 7 if free_x > 0.004 else 1):
        for gy in np.linspace(-free_y, free_y, 13 if free_y > 0.004 else 1):
            clear = True
            nearest = 1.0
            for s in others:
                ow, ol, _ = PARCEL_BY_ID[s.id].size_m
                oc, os_ = abs(math.cos(s.yaw)), abs(math.sin(s.yaw))
                dx = abs(s.pos[0] - center[0] - gx) - (oc * ol + os_ * ow) / 2 - half_x
                dy = abs(s.pos[1] - center[1] - gy) - (os_ * ol + oc * ow) / 2 - half_y
                gap = max(dx, dy)
                nearest = min(nearest, gap)
                if gap < 0:
                    clear = False
                    break
            if clear:
                # Khay: dồn về một phía để còn chỗ cho kiện sau. Vùng gắp: chọn chỗ thoáng nhất.
                pose = pose_if_droppable((float(center[0] + gx), float(center[1] + gy)), yaw, base_z)
                if pose is None:
                    continue
                score = (abs(gx) - abs(gy) + 1e-3 * gy) if in_bin else -min(nearest, 0.08) + 0.05 * abs(gx)
                score += 2.0 * max(0.0, pose.min_grip_z - lowest_grip - base_z)  # ưu tiên chỗ ít phải thả rơi
                if best is None or score < best[0] - 1e-9:
                    best = (score, pose)
    if best is not None:
        return best[1]

    # Xếp chồng: chỉ lên một kiện phẳng, chưa bị đè, đủ đỡ trọng tâm.
    stacks = []
    for s in others:
        ow, ol, oh = PARCEL_BY_ID[s.id].size_m
        top = float(s.pos[2]) + oh / 2
        if s.location == target and s.covered_by is None and s.up_z > 0.99 and ol >= 0.7 * length and ow >= 0.8 * w and top + h <= MAX_STACK_TOP_M:
            stacks.append((top, s))
    for top, s in sorted(stacks, key=lambda t: t[0]):
        pose = pose_if_droppable((float(s.pos[0]), float(s.pos[1])), s.yaw, top)
        if pose is not None:
            return pose
    return None
