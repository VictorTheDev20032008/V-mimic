"""Tầng 5 — đưa lệnh đã chứng nhận thành chuyển động Panda thật (IK vi phân + mô-men khớp).

`PandaExecutor.execute(certified) -> Outcome` là toàn bộ giao diện. MỌI lệnh chuyển động đi qua
`SafeExecutionBoundary.command`, nơi kiểm tra E-Stop và người trong vùng trước từng tick 10 ms.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import Callable

import numpy as np

from .config import GRIPPER_MAX_OPENING_M, LIMITS, PARCEL_BY_ID, max_drop_m
from .geometry import wrap_half_turn
from .panda_env import FINGER_TIP_BELOW_GRIP, TICK_S, ParcelState, ParcelWorld
from .physics_envelope import (
    DROP_TOLERANCE_M,
    CertifiedMove,
    CertifiedPickAndPlace,
    PhysicsEnvelope,
    SafetySignals,
    grasp_pose,
    hand_hits_obstacle,
)
from .physics_gate import SETTLED_SPEED_MPS, MuJoCoWarningTracker, judge_motion, judge_placement
from .schemas import GateVerdict

MAX_JOINT_SPEED = 2.1  # rad/s, trần khớp của Franka Panda
CONTACT_SPEED = 0.050  # m/s khi hạ những cm cuối
CLOSING_SPEED = 0.080  # m/s, tổng hai ngón; kẹp chậm để không đập vào kiện
RELEASE_CLEARANCE = 0.016  # mở thêm khi nhả, vừa đủ để không hất kiện bên cạnh
MAX_REPLANS = 5  # số lần đổi đường khi cảnh thay đổi trong lúc đang mang một kiện


class Halt(Exception):
    """Dừng chuyển động ngay. `code` là ESTOP_ACTIVE, HUMAN_TIMEOUT, PHYSICS_INVALID hoặc IK_LOST."""

    def __init__(self, code: str, message_vi: str) -> None:
        super().__init__(message_vi)
        self.code, self.message_vi = code, message_vi


class SafeExecutionBoundary:
    """Cổng duy nhất phát lệnh chuyển động. Sau khi E-Stop được bấm, không lệnh nào được phát nữa cho tới `arm()`."""

    def __init__(self, world: ParcelWorld, signals: SafetySignals) -> None:
        self.world, self.signals = world, signals
        self.on_tick: Callable[[str], None] | None = None
        self.commands_issued = 0
        self.commands_after_estop = 0
        self.stop_report: dict[str, float] | None = None
        self.arm()
        self.resync()

    def arm(self) -> None:
        """Con người vừa ra lệnh mới. Chỉ gọi từ đó, không bao giờ từ quyết định của bộ não."""
        self._estop_mark = self.signals.estop_count

    @property
    def velocity(self) -> np.ndarray:
        return self._vel.copy()

    @property
    def estopped(self) -> bool:
        """E-Stop đang chốt, hoặc đã được bấm rồi gỡ kể từ lệnh gần nhất của con người."""
        return self.signals.estop_active or self.signals.estop_count != self._estop_mark

    def resync(self) -> None:
        """Lấy lại điểm đặt từ tư thế đo được (đầu mỗi hành động, sau phanh hoặc tạm dừng)."""
        self.world.hold_here()
        self._q = self.world.arm_qpos()
        self.pos, self.yaw = self.world.eef_pos(), self.world.eef_yaw()
        self._vel = np.zeros(3)

    def command(self, pos: np.ndarray, yaw: float, opening: float, force: float, *, payload_kg: float = 0.0, stage: str = "MOVE") -> None:
        """Một tick: kiểm tra an toàn → kẹp trần → IK → kiểm tra lại E-Stop → phát lệnh."""
        if self.estopped:
            self._brake_and_halt()
        if self.signals.human_present:
            self._hold_while_human()
        lim = LIMITS
        want = np.clip(pos, (*lim.ws_min_m[:2], FINGER_TIP_BELOW_GRIP), lim.ws_max_m)
        vel = (want - self.pos) / TICK_S
        dv = vel - self._vel
        dv_max, v_max = lim.max_accel_mps2 * TICK_S, lim.max_speed_mps
        if np.linalg.norm(dv) > dv_max:
            vel = self._vel + dv * (dv_max / np.linalg.norm(dv))
        if np.linalg.norm(vel) > v_max:
            vel = vel * (v_max / np.linalg.norm(vel))
        dyaw = yaw - self.yaw
        dyaw_max = math.radians(lim.max_yaw_rate_dps) * TICK_S
        next_pos, next_yaw = self.pos + vel * TICK_S, self.yaw + float(np.clip(dyaw, -dyaw_max, dyaw_max))
        q, err = self.world.solve_ik(self._q, next_pos, next_yaw)
        q = self._q + np.clip(q - self._q, -MAX_JOINT_SPEED * TICK_S, MAX_JOINT_SPEED * TICK_S)
        if err > 0.02:
            raise Halt("IK_LOST", f"IK lệch {err * 1000:.0f} mm (hoặc hướng tương đương) khỏi quỹ đạo; dừng để an toàn.")
        if self.estopped:  # kiểm tra lần cuối ngay trước khi phát lệnh
            self._brake_and_halt()
        issued_at = time.perf_counter()
        self.world.set_joint_reference(q)
        self.world.set_gripper(opening, force)
        self.commands_issued += 1
        if self.estopped and issued_at > self.signals.estop_at:  # E-Stop chen vào đúng lúc đang phát
            self.commands_after_estop += 1
        self._q, self.pos, self.yaw, self._vel = q, next_pos, next_yaw, vel
        self._advance(payload_kg, stage)

    def wait(self, stage: str) -> None:
        """Một tick không phát lệnh nào: khớp và gripper giữ nguyên lệnh cũ."""
        self._advance(self._held_mass(), stage)

    def _advance(self, payload_kg: float, stage: str) -> None:
        self.world.tick(payload_kg)
        if not self.world.is_finite():
            raise Halt("PHYSICS_INVALID", "Trạng thái vật lý không còn hữu hạn (NaN/Inf).")
        if self.on_tick is not None:
            self.on_tick(stage)

    def _held_mass(self) -> float:
        held = self.world.held_parcel()
        return PARCEL_BY_ID[held].mass_kg if held else 0.0

    def _brake(self, stage: str) -> dict[str, float]:
        """Giữ khớp tại chỗ (phanh). Không phát điểm đặt mới; gripper giữ nguyên lực đang kẹp."""
        start, payload = self.world.eef_pos(), self._held_mass()
        self.world.hold_here()
        ticks = 0
        while ticks < 60:
            self._advance(payload, stage)
            ticks += 1
            if self.world.arm_speed() < 0.01:
                break
        return {"stop_time_sim_s": round(ticks * TICK_S, 3), "stop_distance_m": round(float(np.linalg.norm(self.world.eef_pos() - start)), 4)}

    def _brake_and_halt(self) -> None:
        self.stop_report = self._brake("ESTOP")
        raise Halt("ESTOP_ACTIVE", f"E-Stop: {self.signals.estop_reason or 'người vận hành'}. Robot đã phanh và giữ nguyên tư thế.")

    def _hold_while_human(self) -> None:
        self._brake("HUMAN_PAUSE")
        payload, waited = self._held_mass(), 0.0
        while self.signals.human_present:
            if self.estopped:
                self._brake_and_halt()
            if waited >= LIMITS.human_pause_timeout_s:
                raise Halt("HUMAN_TIMEOUT", "Có người trong vùng quá lâu. Robot vẫn đứng yên, hãy ra lệnh lại khi vùng trống.")
            self._advance(payload, "HUMAN_PAUSE")
            waited += TICK_S
        self.resync()


@dataclass
class Outcome:
    code: str  # OK | GRASP_FAILED | PARCEL_DROPPED | GATE_FAILED | ESTOP_ACTIVE | HUMAN_TIMEOUT | ...
    message_vi: str
    gate: GateVerdict
    grasp_attempts: int | None = None
    release_height_m: float | None = None
    duration_sim_s: float = 0.0

    @property
    def ok(self) -> bool:
        return self.code == "OK"


class _Fail(Exception):
    def __init__(self, code: str, message_vi: str) -> None:
        super().__init__(message_vi)
        self.code, self.message_vi = code, message_vi


class _Interrupted(Exception):
    """Điều kiện `stop_if` của `_line` xảy ra: cảnh không còn như lúc lập kế hoạch."""


class PandaExecutor:
    def __init__(self, world: ParcelWorld, envelope: PhysicsEnvelope, signals: SafetySignals, *, recorder: Callable[[dict], None] | None = None) -> None:
        self.world, self.envelope, self.signals = world, envelope, signals
        self.boundary = SafeExecutionBoundary(world, signals)
        self._recorder = recorder
        self._opening, self._force = world.gripper_command()
        self._payload = 0.0
        self._attempts = 0
        self._release_height: float | None = None

    @property
    def on_tick(self) -> Callable[[str], None] | None:
        return self.boundary.on_tick

    @on_tick.setter
    def on_tick(self, fn: Callable[[str], None] | None) -> None:
        self.boundary.on_tick = fn

    def execute(self, cmd: CertifiedPickAndPlace | CertifiedMove) -> Outcome:
        world = self.world
        before, t0 = world.parcels(), world.sim_time
        self._attempts, self._release_height = 0, None
        world.reset_peaks()
        self.boundary.resync()
        self._opening, self._force = world.gripper_command()  # nối tiếp lực đang kẹp, nên kiện đang giữ không rơi
        code, message = "OK", ""
        with MuJoCoWarningTracker(world) as tracker:
            try:
                if isinstance(cmd, CertifiedPickAndPlace):
                    self._pick_and_place(cmd)
                else:
                    self._move(cmd)
            except (Halt, _Fail) as exc:
                code, message = exc.code, exc.message_vi
            if code != "PHYSICS_INVALID":
                try:
                    self._let_things_land()
                except Halt as exc:
                    code, message = exc.code, exc.message_vi
        if isinstance(cmd, CertifiedPickAndPlace):
            gate = judge_placement(world, cmd.parcel_id, cmd.target_id, before, tracker.warnings)
        else:
            gate = judge_motion(world, before, tracker.warnings)
        if code == "OK" and not gate.passed:
            code, message = "GATE_FAILED", "Physics Gate không đạt: " + "; ".join(gate.failures_vi)
        return Outcome(code, message or "Đạt Physics Gate", gate, self._attempts or None, self._release_height, round(world.sim_time - t0, 2))

    # -- chuỗi động tác ----------------------------------------------------------

    def _pick_and_place(self, c: CertifiedPickAndPlace) -> None:
        spec = PARCEL_BY_ID[c.parcel_id]
        if c.already_held:
            self._opening, self._force = _squeeze(c.parcel_id, c.grip_force_n), c.grip_force_n
        else:
            self._grasp(c)
        self._payload = spec.mass_kg
        c, z = self._carry(c)
        place = c.place
        self._line(np.array([*place.xy, z]), place.yaw, CONTACT_SPEED, "LOWER")
        self._require_held(c.parcel_id, "khi hạ xuống")
        self._dwell(8, "LOWER")

        drop = z - self._held_offset(c.parcel_id) - place.support_z
        if drop > max_drop_m(c.parcel_id) + DROP_TOLERANCE_M:
            raise _Fail("RELEASE_BLOCKED", f"Không nhả: {c.parcel_id} sẽ rơi {drop * 1000:.0f} mm, quá sức chịu của kiện.")
        self._release_height = round(max(0.0, drop), 4)
        self._payload = 0.0
        self._slide_gripper(min(GRIPPER_MAX_OPENING_M, spec.size_m[0] + RELEASE_CLEARANCE), LIMITS.max_grip_force_n, 0.10, "RELEASE")
        self._dwell(12, "RELEASE")
        self._line(self._at(z=max(c.transit_z, z + 0.08)), place.yaw, min(c.speed_mps, 0.40), "RETREAT")
        self._opening = GRIPPER_MAX_OPENING_M
        self._dwell(30, "SETTLE")

    def _carry(self, c: CertifiedPickAndPlace) -> tuple[CertifiedPickAndPlace, float]:
        """Nhấc lên, băng qua, hạ tới sát chỗ đặt. Khay hoặc vật cản đổi chỗ giữa đường thì chứng nhận lại rồi đi đường mới."""
        for _ in range(MAX_REPLANS):
            verdict = self.envelope.recheck(c)
            if not isinstance(verdict.certified, CertifiedPickAndPlace):
                raise _Fail(verdict.reject_code, verdict.message_vi)
            c = verdict.certified
            place, stale = c.place, self._watch_the_layout(c)
            self._line(self._at(z=max(c.transit_z, float(self.boundary.pos[2]))), self.boundary.yaw, min(c.speed_mps, 0.40), "LIFT")
            self._require_held(c.parcel_id, "khi nhấc lên")
            try:
                self._line(np.array([*place.xy, c.transit_z]), place.yaw, c.speed_mps, "TRANSIT", stop_if=stale)
                self._require_held(c.parcel_id, "khi di chuyển")
                c = self.envelope.aim(c)
                place = c.place
                self._line(np.array([*place.xy, c.transit_z]), place.yaw, 0.10, "TRANSIT", stop_if=stale)
                z = max(place.support_z + self._held_offset(c.parcel_id) + c.release_height_m, place.min_grip_z)
                self._line(np.array([*place.xy, min(z + 0.018, c.transit_z)]), place.yaw, min(c.speed_mps, 0.30), "LOWER", stop_if=stale)
                return c, z
            except _Interrupted:
                pass
        raise _Fail("TARGET_CHANGED", f"Bàn thay đổi liên tục trong lúc robot đang giữ {c.parcel_id}.")

    def _watch_the_layout(self, c: CertifiedPickAndPlace) -> Callable[[], bool]:
        """Chỉ báo động khi thay đổi thật sự ảnh hưởng tới chỗ đặt hoặc độ cao băng qua của `c`."""
        seen = self.world.layout_revision

        def stale() -> bool:
            nonlocal seen
            if self.world.layout_revision == seen:
                return False
            seen = self.world.layout_revision
            now = self.envelope.recheck(c).certified
            return (not isinstance(now, CertifiedPickAndPlace) or now.transit_z > c.transit_z + 1e-3
                    or not np.allclose((*now.place.xy, now.place.support_z), (*c.place.xy, c.place.support_z), atol=1e-3))
        return stale

    def _grasp(self, c: CertifiedPickAndPlace) -> None:
        spec = PARCEL_BY_ID[c.parcel_id]
        for attempt in range(1, LIMITS.max_grasp_retries + 2):
            self._attempts = attempt
            s = self.world.parcels()[c.parcel_id]  # vị trí mới nhất, kể cả khi kiện vừa bị xê dịch
            if s.location == "floor" or not s.upright:
                raise _Fail("GRASP_FAILED", f"{c.parcel_id} đã lật hoặc rơi khỏi bàn.")
            g = grasp_pose(self.world, s)
            top = float(s.pos[2]) + spec.size_m[2] / 2
            hover = max(top + c.approach_height_m, g.z + 0.05)
            self._force, self._payload = LIMITS.max_grip_force_n, 0.0
            self._opening = min(GRIPPER_MAX_OPENING_M, spec.size_m[0] + 0.020)  # chỉ hé vừa đủ để không chạm kiện bên cạnh
            if np.linalg.norm(self.boundary.pos[:2] - g.xy) > 0.005 and self.boundary.pos[2] < c.transit_z - 0.01:
                self._line(self._at(z=c.transit_z), self.boundary.yaw, c.speed_mps, "APPROACH")
            # Bay chéo xuống điểm chờ, nhưng không thấp hơn độ cao băng qua khi còn xa kiện.
            self._line(np.array([*g.xy, max(hover, c.transit_z)]), g.yaw, c.speed_mps, "APPROACH")
            if hand_hits_obstacle(self.world, g.xy, g.yaw):
                raise _Fail("PATH_BLOCKED", f"Vật cản vừa xuất hiện ngay chỗ {c.parcel_id}, bàn kẹp không hạ xuống được.")
            try:
                bumped = self._watch_for_bump(c.parcel_id, s)
                self._line(np.array([*g.xy, g.z + 0.012]), g.yaw, min(c.speed_mps, 0.30), "DESCEND", stop_if=bumped)
                self._line(np.array([*g.xy, g.z]), g.yaw, CONTACT_SPEED * 2, "DESCEND", stop_if=bumped)
            except _Interrupted:
                self._line(self._at(z=max(hover, float(self.boundary.pos[2]) + 0.03)), self.boundary.yaw, min(c.speed_mps, 0.30), "RETRY")
                continue
            self._slide_gripper(_squeeze(c.parcel_id, c.grip_force_n), c.grip_force_n, CLOSING_SPEED, "GRASP")
            self._dwell(12, "GRASP")
            self._payload = spec.mass_kg if self.world.held_parcel() == c.parcel_id else 0.0
            self._line(self._at(z=g.z + 0.02), g.yaw, 0.12, "LIFT")
            if self.world.held_parcel() == c.parcel_id:
                return
            self._payload = 0.0
            self._slide_gripper(GRIPPER_MAX_OPENING_M, LIMITS.max_grip_force_n, 0.16, "RETRY")
            self._line(self._at(z=hover), g.yaw, c.speed_mps, "RETRY")
        raise _Fail("GRASP_FAILED", f"Không kẹp được {c.parcel_id} sau {self._attempts} lần thử.")

    def _watch_for_bump(self, pid: str, planned: ParcelState) -> Callable[[], bool]:
        """Trong lúc hạ xuống, ngón chưa được chạm gì: kiện lệch khỏi kế hoạch, có lực chạm, hay vật cản chen vào là rút lên ngay."""
        def bumped() -> bool:
            pos, yaw = self.world.parcel_pose(pid)
            return (float(np.linalg.norm(np.asarray(pos)[:2] - planned.pos[:2])) > 0.004
                    or abs(wrap_half_turn(yaw - planned.yaw)) > math.radians(4) or self.world.touches_robot(pid)
                    or hand_hits_obstacle(self.world, (planned.pos[0], planned.pos[1]), planned.yaw))
        return bumped

    def _move(self, c: CertifiedMove) -> None:
        held = self.world.held_parcel()
        self._payload = PARCEL_BY_ID[held].mass_kg if held else 0.0
        if held:
            self._opening, self._force = _squeeze(held, c.grip_force_n), c.grip_force_n
        target, here = np.asarray(c.position), self.boundary.pos
        open_first = c.gripper_open and not held and self._opening < GRIPPER_MAX_OPENING_M - 1e-3
        straight = np.linalg.norm(target[:2] - here[:2]) < 0.002 and abs(c.yaw - self.boundary.yaw) < math.radians(1)
        layout = self.world.layout_revision

        def changed() -> bool:
            return self.world.layout_revision != layout

        try:
            if open_first or not straight:  # đi vòng trên cao, không quét ngang hay xoay sát mặt bàn
                self._line(self._at(z=max(c.cruise_z, float(here[2]))), self.boundary.yaw, c.speed_mps, "MOVE", stop_if=changed)
                if open_first:
                    self._slide_gripper(GRIPPER_MAX_OPENING_M, LIMITS.max_grip_force_n, 0.12, "MOVE")
                self._line(np.array([target[0], target[1], c.cruise_z]), c.yaw, c.speed_mps, "MOVE", stop_if=changed)
            self._line(target, c.yaw, min(c.speed_mps, 0.20), "MOVE", stop_if=changed)
        except _Interrupted:
            raise _Fail("SCENE_CHANGED", "Khay hoặc vật cản vừa đổi chỗ khi tay đang di chuyển. Robot đã dừng, hãy quan sát lại.") from None
        if c.gripper_open and held:
            self._payload = 0.0
            self._slide_gripper(GRIPPER_MAX_OPENING_M, LIMITS.max_grip_force_n, 0.12, "MOVE")
        elif not c.gripper_open and not held:
            self._slide_gripper(0.0, c.grip_force_n, CLOSING_SPEED, "MOVE")
        self._dwell(20, "SETTLE")

    # -- động tác cơ sở -----------------------------------------------------------

    def _at(self, *, z: float) -> np.ndarray:
        return np.array([self.boundary.pos[0], self.boundary.pos[1], z])

    def _command(self, pos: np.ndarray, yaw: float, stage: str) -> None:
        self.boundary.command(pos, yaw, self._opening, self._force, payload_kg=self._payload, stage=stage)
        if self._recorder is not None:
            self._recorder({
                "t": self.world.sim_time, "stage": stage, "q": self.world.arm_qpos(), "eef": self.world.eef_pos(),
                "yaw": self.world.eef_yaw(), "opening": self.world.gripper_opening(),
                "cmd_pos": self.boundary.pos.copy(), "cmd_yaw": self.boundary.yaw, "cmd_opening": self._opening,
            })

    def _line(self, target: np.ndarray, yaw: float, speed: float, stage: str, stop_if: Callable[[], bool] | None = None) -> None:
        """Đường thẳng với biên dạng quintic (vận tốc, gia tốc bằng 0 ở hai đầu)."""
        start, yaw0 = self.boundary.pos.copy(), self.boundary.yaw
        delta, dyaw = target - start, yaw - yaw0
        dist = float(np.linalg.norm(delta))
        duration = max(1.875 * dist / speed, math.sqrt(5.78 * dist / (0.8 * LIMITS.max_accel_mps2)),
                       1.875 * abs(dyaw) / math.radians(0.8 * LIMITS.max_yaw_rate_dps))
        n = max(1, math.ceil(duration / TICK_S))
        for i in range(1, n + 1):
            u = i / n
            k = u * u * u * (10 - 15 * u + 6 * u * u)
            self._command(start + k * delta, yaw0 + k * dyaw, stage)
            if stop_if is not None and stop_if():
                self._coast_to_stop(stage)
                raise _Interrupted
        for _ in range(150):  # bắt kịp nếu biên an toàn đã hãm bớt giữa đường
            if np.linalg.norm(target - self.boundary.pos) < 5e-4 and abs(yaw - self.boundary.yaw) < 0.01:
                break
            self._command(target, yaw, stage)

    def _coast_to_stop(self, stage: str) -> None:
        """Hãm đều theo hướng đang đi, trong trần gia tốc, để đoạn đường mới bắt đầu từ đứng yên."""
        slower = 0.8 * LIMITS.max_accel_mps2 * TICK_S
        while (speed := float(np.linalg.norm(self.boundary.velocity))) > 1e-4:
            step = self.boundary.velocity / speed * max(0.0, speed - slower) * TICK_S
            self._command(self.boundary.pos + step, self.boundary.yaw, stage)

    def _dwell(self, ticks: int, stage: str) -> None:
        pos, yaw = self.boundary.pos.copy(), self.boundary.yaw
        for _ in range(ticks):
            self._command(pos, yaw, stage)

    def _slide_gripper(self, opening: float, force: float, speed: float, stage: str) -> None:
        self._force = force
        pos, yaw = self.boundary.pos.copy(), self.boundary.yaw
        start = self._opening
        n = max(1, math.ceil(abs(opening - start) / speed / TICK_S))
        for i in range(1, n + 1):
            self._opening = start + (opening - start) * i / n
            self._command(pos, yaw, stage)

    def _let_things_land(self) -> None:
        """Không phát lệnh nào; chờ kiện rơi hoặc lăn xong rồi mới chấm (tối đa 1 giây mô phỏng)."""
        calm = 0
        for _ in range(100):
            self.boundary.wait("SETTLE")
            moving = any(s.speed > SETTLED_SPEED_MPS and s.location != "gripper" for s in self.world.parcels().values())
            calm = 0 if moving else calm + 1
            if calm >= 5:  # vật vừa tuột tay có vận tốc gần 0 trong vài tick đầu
                return

    def _held_offset(self, pid: str) -> float:
        s = self.world.parcels()[pid]
        return float(self.world.eef_pos()[2] - (s.pos[2] - PARCEL_BY_ID[pid].size_m[2] / 2))

    def _require_held(self, pid: str, when_vi: str) -> None:
        if self.world.held_parcel() != pid:
            raise _Fail("PARCEL_DROPPED", f"{pid} tuột khỏi gripper {when_vi}.")


def _squeeze(pid: str, force_n: float) -> float:
    """Độ mở ra lệnh khi kẹp: sâu hơn bề mặt kiện đúng bằng độ lún cần để đạt lực kẹp (kp gripper = 1000 N/m)."""
    return max(0.0, PARCEL_BY_ID[pid].size_m[0] - 2 * (force_n / 1000.0) - 0.004)
