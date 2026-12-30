"""
V-Mimic v10.0 — Real Overhead RGB-D Camera Object Perception
------------------------------------------------------------
Distinguishes REAL camera-based perception (`RGB_CAMERA_PERCEPTION`) from
privileged simulator ground truth (`PRIVILEGED_SIM`).

Uses the MuJoCo `overhead_cam` RGB + Depth images, exact camera intrinsics
and extrinsics (`cam_xpos`, `cam_xmat`, `cam_fovy`), HSV color segmentation,
connected components, depth back-projection, and 2D PCA yaw estimation to
detect:
  - Equipment kit items: `vnpt_modem`, `power_adapter`, `cable_pack`, `sim_kit`, `distractor_box`
  - Target trays: `tray_red`, `tray_blue`
  - Dynamic obstacle: `obstacle_block`
  - Human hand intrusion: `human_hand_zone`

Supports realistic degradation (`pixel_noise_std`, `occlusion_rect`) so
low-confidence detection (`confidence < 0.65`) genuinely triggers active
re-observation or human clarification.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from typing import Any, Literal

import cv2
import mujoco
import numpy as np

ObservationMode = Literal["RGB_CAMERA_PERCEPTION", "PRIVILEGED_SIM"]


@dataclass
class DetectedEntity:
    entity_id: str
    pos_xyz: np.ndarray
    yaw_rad: float
    dims_xyz: list[float]
    confidence: float
    pixel_area: int
    bbox_px: tuple[int, int, int, int]
    source: ObservationMode = "RGB_CAMERA_PERCEPTION"

    def to_dict(self) -> dict[str, Any]:
        return {
            "entity_id": self.entity_id,
            "pos_xyz": [round(float(v), 4) for v in self.pos_xyz],
            "yaw_rad": round(float(self.yaw_rad), 4),
            "dims_xyz": [round(float(v), 4) for v in self.dims_xyz],
            "confidence": round(float(self.confidence), 3),
            "pixel_area": int(self.pixel_area),
            "bbox_px": list(self.bbox_px),
            "source": self.source,
        }


# Below this length/width ratio an item counts as square (the closest rectangular item is 1.3).
SQUARE_ASPECT = 1.15


class CameraObjectDetector:
    """Projects overhead RGB-D MuJoCo frames into metric 3D object & tray detections."""

    def __init__(self, camera_name: str = "overhead_cam") -> None:
        self.camera_name = camera_name
        self._prev_frame_hash: str | None = None
        self._frame_frozen_count: int = 0
        self._baseline_border_fp: np.ndarray | None = None

    def reset_health(self) -> None:
        """Resets camera health / staleness tracking state (call between independent episodes)."""
        self._prev_frame_hash = None
        self._frame_frozen_count = 0
        self._baseline_border_fp = None

    @staticmethod
    def _backproject_pixels(
        ys: np.ndarray,
        xs: np.ndarray,
        depths: np.ndarray,
        width: int,
        height: int,
        fovy_deg: float,
        cam_pos: np.ndarray,
        cam_rot: np.ndarray,
    ) -> np.ndarray:
        """
        Converts pixel coordinates (xs, ys) + MuJoCo linear depth buffer (meters
        along camera -Z optical axis) into world 3D points (N, 3).
        """
        fy = 0.5 * height / math.tan(math.radians(fovy_deg) * 0.5)
        fx = fy  # square pixels in MuJoCo
        cx = 0.5 * (width - 1)
        cy = 0.5 * (height - 1)

        # In MuJoCo OpenGL camera frame: +X right, +Y up, -Z forward
        x_cam = (xs - cx) / fx * depths
        y_cam = -(ys - cy) / fy * depths
        z_cam = -depths
        pts_cam = np.stack([x_cam, y_cam, z_cam], axis=1)
        return pts_cam @ cam_rot.T + cam_pos[None, :]

    @staticmethod
    def _estimate_yaw(pts_xy: np.ndarray) -> tuple[float, float, float]:
        if len(pts_xy) < 6:
            return 0.0, 0.04, 0.04
        c = pts_xy.mean(axis=0)
        d = pts_xy - c
        cov = np.cov(d.T)
        vals, vecs = np.linalg.eigh(cov)
        order = np.argsort(vals)[::-1]
        major = vecs[:, order[0]]
        yaw = math.atan2(float(major[1]), float(major[0]))
        # Normalize yaw to [-pi/2, pi/2] (symmetric box ambiguity)
        while yaw > math.pi / 2:
            yaw -= math.pi
        while yaw < -math.pi / 2:
            yaw += math.pi
        proj_maj = d @ vecs[:, order[0]]
        proj_min = d @ vecs[:, order[1]]
        len_maj = float(np.percentile(proj_maj, 97) - np.percentile(proj_maj, 3))
        len_min = float(np.percentile(proj_min, 97) - np.percentile(proj_min, 3))
        if len_maj < SQUARE_ASPECT * len_min:
            # A square top (cable pack) has no major axis, so PCA returns an arbitrary angle and the jaws
            # close on a corner. Use the edges instead; either pair of faces is a valid grasp.
            edge_deg = cv2.minAreaRect((pts_xy * 1000.0).astype(np.float32))[2]
            yaw = math.radians((edge_deg + 45.0) % 90.0 - 45.0)
        return yaw, max(len_maj, 0.02), max(len_min, 0.02)

    @staticmethod
    def _linearize_depth_if_needed(depth: np.ndarray, model: mujoco.MjModel) -> np.ndarray:
        # In MuJoCo >=3.0 Renderer.enable_depth_rendering() returns metric z directly in meters!
        # Guard against edge-case normalized [0,1] buffers just in case.
        if depth.max() <= 1.001 and depth.min() >= 0.0:
            extent = float(model.stat.extent)
            near = float(model.vis.map.znear) * extent
            far = float(model.vis.map.zfar) * extent
            z = near / (1.0 - depth * (1.0 - near / far))
            return z
        return depth

    def detect_scene(
        self,
        env: Any,
        pixel_noise_std: float = 0.0,
        occlusion_rect: tuple[int, int, int, int] | None = None,
        rng: np.random.Generator | None = None,
    ) -> dict[str, Any]:
        """
        Renders overhead RGB + Depth from `env`, optionally injects camera noise / occlusion,
        and returns structured metric 3D detections + annotated RGB image.
        """
        rgb, raw_depth = env.render_rgb_depth(camera=self.camera_name)
        depth = self._linearize_depth_if_needed(raw_depth.astype(np.float64), env.model)
        h, w = rgb.shape[:2]

        obs_rgb = rgb.copy()
        if pixel_noise_std > 0.0:
            gen = rng if rng is not None else np.random.default_rng(0)
            noise = gen.normal(0.0, pixel_noise_std, size=obs_rgb.shape)
            obs_rgb = np.clip(obs_rgb.astype(np.float32) + noise, 0, 255).astype(np.uint8)
        if occlusion_rect is not None:
            x1, y1, x2, y2 = occlusion_rect
            obs_rgb[max(0, y1):min(h, y2), max(0, x1):min(w, x2)] = (60, 65, 72)

        cam_id = int(mujoco.mj_name2id(env.model, mujoco.mjtObj.mjOBJ_CAMERA, self.camera_name))
        cam_pos = env.data.cam_xpos[cam_id].copy()
        cam_rot = env.data.cam_xmat[cam_id].reshape(3, 3).copy()
        fovy_deg = float(env.model.cam_fovy[cam_id])

        # Camera health / staleness monitor (downsampled frame hash + static border fingerprint)
        small_rgb = cv2.resize(obs_rgb, (32, 24), interpolation=cv2.INTER_AREA)
        frame_hash = hashlib.sha256(small_rgb.tobytes()).hexdigest()[:16]
        if self._prev_frame_hash is not None and frame_hash == self._prev_frame_hash:
            self._frame_frozen_count += 1
        else:
            self._frame_frozen_count = 1
            self._prev_frame_hash = frame_hash
        bw_px = max(2, min(6, h // 20, w // 20))
        border_pixels = np.concatenate(
            [
                obs_rgb[:bw_px, :, :].reshape(-1, 3),
                obs_rgb[-bw_px:, :, :].reshape(-1, 3),
                obs_rgb[:, :bw_px, :].reshape(-1, 3),
                obs_rgb[:, -bw_px:, :].reshape(-1, 3),
            ],
            axis=0,
        )
        border_fp = border_pixels.mean(axis=0).astype(np.float32)
        if self._baseline_border_fp is None:
            self._baseline_border_fp = border_fp.copy()
            border_shifted = False
        else:
            border_shifted = bool(float(np.linalg.norm(border_fp - self._baseline_border_fp)) > 45.0)

        # Backproject full height map relative to tabletop (z=0.0) to exclude robot arms / table background
        yy, xx = np.mgrid[0:h, 0:w]
        pts_world = self._backproject_pixels(
            yy.reshape(-1), xx.reshape(-1), depth.reshape(-1), w, h, fovy_deg, cam_pos, cam_rot
        ).reshape(h, w, 3)
        z_map = pts_world[:, :, 2]
        x_map = pts_world[:, :, 0]
        y_map = pts_world[:, :, 1]

        # Valid tabletop region mask (excludes robot pedestal at x < -0.14)
        ws_mask = (x_map >= -0.13) & (x_map <= 0.36) & (y_map >= -0.32) & (y_map <= 0.32)

        # Illumination-invariant tabletop white-balance & gain normalization (0.55x - 1.35x)
        hsv_raw = cv2.cvtColor(obs_rgb, cv2.COLOR_RGB2HSV)
        S_raw, V_raw = hsv_raw[:, :, 1], hsv_raw[:, :, 2]
        table_z = (z_map >= -0.004) & (z_map <= 0.004)
        table_mask = ws_mask & table_z & (S_raw <= 35) & (V_raw >= 20) & (V_raw <= 235)
        if int(table_mask.sum()) < 200:
            # Slightly cool-tinted MuJoCo worktable sits around S~55; widen S smoothly when needed
            table_mask = ws_mask & table_z & (S_raw <= 75) & (V_raw >= 20) & (V_raw <= 235)
        target_table_rgb = np.array([128.0, 140.0, 147.0], dtype=np.float32)
        if int(table_mask.sum()) >= 30:
            med_rgb = np.median(obs_rgb[table_mask], axis=0).astype(np.float32)
            gain = np.clip(target_table_rgb / np.maximum(med_rgb, 1.0), 0.88, 2.20)
        else:
            gain = np.ones(3, dtype=np.float32)
        norm_rgb = np.clip(obs_rgb.astype(np.float32) * gain[None, None, :], 0.0, 255.0).astype(np.uint8)
        hsv = cv2.cvtColor(norm_rgb, cv2.COLOR_RGB2HSV)
        H, S, V = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
        tab_v = float(np.median(V[table_mask])) if int(table_mask.sum()) >= 30 else 147.0

        def _entity_from_mask(
            bm: np.ndarray,
            stats_row: np.ndarray,
            entity_id: str,
            expected_area: int,
            *,
            use_perimeter_center: bool = False,
        ) -> DetectedEntity:
            best_a = int(stats_row[cv2.CC_STAT_AREA])
            pts = pts_world[bm]
            if use_perimeter_center and len(pts) >= 20:
                # Perimeter midpoint & world-axis extents stay centered and axis-aligned even when 1-4 items cover the tray floor
                x_lo, x_hi = float(np.percentile(pts[:, 0], 1)), float(np.percentile(pts[:, 0], 99))
                y_lo, y_hi = float(np.percentile(pts[:, 1], 1)), float(np.percentile(pts[:, 1], 99))
                cx = 0.5 * (x_lo + x_hi)
                cy = 0.5 * (y_lo + y_hi)
                z_top = float(np.percentile(pts[:, 2], 88))
                cz = max(0.008, 0.5 * z_top)
                yaw, lmaj, lmin = 0.0, max(x_hi - x_lo, 0.02), max(y_hi - y_lo, 0.02)
            else:
                cx = float(np.median(pts[:, 0]))
                cy = float(np.median(pts[:, 1]))
                z_top = float(np.percentile(pts[:, 2], 88))
                cz = max(0.008, 0.5 * z_top)
                yaw, lmaj, lmin = self._estimate_yaw(pts[:, :2])

            bx = int(stats_row[cv2.CC_STAT_LEFT])
            by = int(stats_row[cv2.CC_STAT_TOP])
            bw = int(stats_row[cv2.CC_STAT_WIDTH])
            bh = int(stats_row[cv2.CC_STAT_HEIGHT])

            # Confidence penalizes partial occlusion / noise / tiny blobs
            area_ratio = min(best_a / max(expected_area, 1), 1.0)
            conf = 0.55 + 0.42 * area_ratio
            if pixel_noise_std > 12.0:
                conf -= min(0.32, (pixel_noise_std - 12.0) / 70.0)
            if occlusion_rect is not None:
                ox1, oy1, ox2, oy2 = occlusion_rect
                inter_x = max(0, min(bx + bw, ox2) - max(bx, ox1))
                inter_y = max(0, min(by + bh, oy2) - max(by, oy1))
                if inter_x * inter_y > 0:
                    conf *= 0.45
            conf = float(np.clip(conf, 0.10, 0.98))

            return DetectedEntity(
                entity_id=entity_id,
                pos_xyz=np.array([cx, cy, cz], dtype=np.float64),
                yaw_rad=yaw,
                dims_xyz=[lmaj, lmin, max(0.014, z_top)],
                confidence=conf,
                pixel_area=best_a,
                bbox_px=(bx, by, bx + bw, by + bh),
                source="RGB_CAMERA_PERCEPTION",
            )

        def _extract_largest_blob(
            mask: np.ndarray,
            min_area: int,
            max_area: int,
            entity_id: str,
            expected_area: int,
            *,
            use_perimeter_center: bool = False,
        ) -> DetectedEntity | None:
            m = (mask & ws_mask).astype(np.uint8)
            n_lbl, labels, stats, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
            best_i = -1
            best_a = 0
            for i in range(1, n_lbl):
                area = int(stats[i, cv2.CC_STAT_AREA])
                if min_area <= area <= max_area and area > best_a:
                    best_a = area
                    best_i = i
            if best_i < 0:
                return None
            return _entity_from_mask(
                labels == best_i,
                stats[best_i],
                entity_id,
                expected_area,
                use_perimeter_center=use_perimeter_center,
            )

        scale_px = (w * h) / (320.0 * 240.0)
        objects: dict[str, DetectedEntity] = {}
        trays: dict[str, dict[str, Any]] = {}
        distractor_rejected_count = 0

        # Illumination-invariant color masks (OpenCV HSV: H in [0..179], tab_v-relative V thresholds)
        # Low-height tabletop object mask prevents grabbing high robot arm parts
        obj_z = (z_map >= 0.008) & (z_map <= 0.068)
        modem_v_min = max(185, min(220, int(tab_v + 40)))
        adapter_v_max = max(75, min(115, int(tab_v * 0.72)))
        color_v_min = max(95, min(145, int(tab_v * 0.78)))

        m_modem = obj_z & (S <= 48) & (V >= modem_v_min)
        m_adapter = obj_z & (V <= adapter_v_max) & (S <= 135)
        m_cable = obj_z & (H >= 15) & (H <= 32) & (S >= 120) & (V >= color_v_min)
        m_sim = obj_z & (H >= 85) & (H <= 99) & (S >= 120) & (V >= color_v_min)
        m_emerald = obj_z & (H >= 52) & (H <= 79) & (S >= 95) & (V >= max(85, color_v_min - 15))
        m_dist = obj_z & (H >= 125) & (H <= 155) & (S >= 90) & (V >= max(85, color_v_min - 20))

        custom_specs = getattr(getattr(env, "cfg", None), "custom_item_specs", None)
        if custom_specs:
            slot_masks = {
                "charcoal_dark": m_adapter,
                "amber_orange": m_cable,
                "cyan_teal": m_sim,
                "emerald_green": m_emerald,
                "magenta_violet": m_dist,
            }
            for sku_id, spec in custom_specs.items():
                slot = str(spec.get("color_slot", ""))
                if slot == "ivory_led":
                    m_ivory_ws = (m_modem & ws_mask).astype(np.uint8)
                    n_il, i_labels, i_stats, _ = cv2.connectedComponentsWithStats(m_ivory_ws, connectivity=8)
                    imin, imax, iexp = int(90 * scale_px), int(1500 * scale_px), int(340 * scale_px)
                    led_global = obj_z & (H >= 50) & (H <= 95) & (S >= 55) & (V >= 50)
                    dil_kernel = np.ones((5, 5), dtype=np.uint8)
                    best_iv: tuple[int, int, DetectedEntity] | None = None
                    for i in range(1, n_il):
                        area = int(i_stats[i, cv2.CC_STAT_AREA])
                        if not (imin <= area <= imax):
                            continue
                        bm = i_labels == i
                        cand = _entity_from_mask(bm, i_stats[i], sku_id, iexp)
                        dil_bm = cv2.dilate(bm.astype(np.uint8), dil_kernel, iterations=1) > 0
                        led_px = int((led_global & dil_bm).sum())
                        if led_px >= max(3, int(3 * scale_px)):
                            key = (led_px, area)
                            if best_iv is None or key > (best_iv[0], best_iv[1]):
                                best_iv = (led_px, area, cand)
                        else:
                            distractor_rejected_count += 1
                    if best_iv is not None:
                        objects[sku_id] = best_iv[2]
                elif slot in slot_masks:
                    d = _extract_largest_blob(
                        slot_masks[slot], int(60 * scale_px), int(1400 * scale_px), sku_id, int(230 * scale_px)
                    )
                    if d is not None:
                        objects[sku_id] = d
            if "distractor_box" not in objects and not any(
                str(s.get("color_slot", "")) == "magenta_violet" for s in custom_specs.values()
            ):
                d_dist = _extract_largest_blob(
                    m_dist, int(60 * scale_px), int(1200 * scale_px), "distractor_box", int(210 * scale_px)
                )
                if d_dist is not None:
                    objects["distractor_box"] = d_dist
        else:
            # Lookalike-resistant vnpt_modem verification: green LED strip + aspect ratio [1.18..1.75]
            m_modem_ws = (m_modem & ws_mask).astype(np.uint8)
            n_mlbl, m_labels, m_stats, _ = cv2.connectedComponentsWithStats(m_modem_ws, connectivity=8)
            modem_min_a, modem_max_a, modem_exp_a = int(110 * scale_px), int(1500 * scale_px), int(380 * scale_px)
            led_global = obj_z & (H >= 50) & (H <= 95) & (S >= 55) & (V >= 50)
            dil_kernel = np.ones((5, 5), dtype=np.uint8)
            best_modem: tuple[int, int, DetectedEntity] | None = None
            for i in range(1, n_mlbl):
                area = int(m_stats[i, cv2.CC_STAT_AREA])
                if not (modem_min_a <= area <= modem_max_a):
                    continue
                bm = m_labels == i
                cand = _entity_from_mask(bm, m_stats[i], "vnpt_modem", modem_exp_a)
                aspect = float(cand.dims_xyz[0]) / max(float(cand.dims_xyz[1]), 1e-4)
                dil_bm = cv2.dilate(bm.astype(np.uint8), dil_kernel, iterations=1) > 0
                led_px = int((led_global & dil_bm).sum())
                if (1.18 <= aspect <= 1.75) and (led_px >= max(4, int(4 * scale_px))):
                    key = (led_px, area)
                    if best_modem is None or key > (best_modem[0], best_modem[1]):
                        best_modem = (led_px, area, cand)
                else:
                    distractor_rejected_count += 1
            if best_modem is not None:
                objects["vnpt_modem"] = best_modem[2]

            det_specs = [
                ("power_adapter", m_adapter, int(70 * scale_px), int(1200 * scale_px), int(230 * scale_px)),
                ("cable_pack", m_cable, int(70 * scale_px), int(1200 * scale_px), int(240 * scale_px)),
                ("sim_kit", m_sim, int(70 * scale_px), int(1200 * scale_px), int(230 * scale_px)),
                ("distractor_box", m_dist, int(60 * scale_px), int(1200 * scale_px), int(210 * scale_px)),
            ]
            for eid, mask, amin, amax, aexp in det_specs:
                d = _extract_largest_blob(mask, amin, amax, eid, aexp)
                if d is not None:
                    objects[eid] = d

        # Trays (larger blobs; perimeter-midpoint centering stays accurate even with items inside)
        tray_z = (z_map >= -0.005) & (z_map <= 0.055)
        tray_v_min = max(80, min(120, int(tab_v * 0.65)))
        m_red = tray_z & ((H <= 10) | (H >= 170)) & (S >= 120) & (V >= tray_v_min)
        m_blue = tray_z & (H >= 100) & (H <= 128) & (S >= 105) & (V >= tray_v_min)
        t_red = _extract_largest_blob(
            m_red, int(600 * scale_px), int(16000 * scale_px), "tray_red", int(2400 * scale_px), use_perimeter_center=True
        )
        t_blue = _extract_largest_blob(
            m_blue, int(600 * scale_px), int(16000 * scale_px), "tray_blue", int(2400 * scale_px), use_perimeter_center=True
        )
        if t_red is not None:
            r_hx = round(max(0.070, 0.5 * float(t_red.dims_xyz[0]) - 0.005), 4)
            r_hy = round(max(0.070, 0.5 * float(t_red.dims_xyz[1]) - 0.005), 4)
            trays["tray_red"] = {
                "pos": [float(t_red.pos_xyz[0]), float(t_red.pos_xyz[1]), 0.005],
                "color": "red",
                "category": "fiber_home",
                "radius": max(r_hx, r_hy),
                "half_xy": [r_hx, r_hy],
                "confidence": round(t_red.confidence, 3),
                "source": "RGB_CAMERA_PERCEPTION",
            }
        if t_blue is not None:
            b_hx = round(max(0.070, 0.5 * float(t_blue.dims_xyz[0]) - 0.005), 4)
            b_hy = round(max(0.070, 0.5 * float(t_blue.dims_xyz[1]) - 0.005), 4)
            trays["tray_blue"] = {
                "pos": [float(t_blue.pos_xyz[0]), float(t_blue.pos_xyz[1]), 0.005],
                "color": "blue",
                "category": "express_business",
                "radius": max(b_hx, b_hy),
                "half_xy": [b_hx, b_hy],
                "confidence": round(t_blue.confidence, 3),
                "source": "RGB_CAMERA_PERCEPTION",
            }

        # Obstacle block (orange, tall: z_top > 0.075 m)
        m_obs = (z_map >= 0.045) & (z_map <= 0.145) & (H >= 7) & (H <= 18) & (S >= 120) & (V >= max(90, color_v_min - 15))
        d_obs = _extract_largest_blob(m_obs, int(80 * scale_px), int(2500 * scale_px), "obstacle_block", int(420 * scale_px))
        obstacle_xyz = d_obs.pos_xyz.tolist() if d_obs is not None else None

        # Human hand intrusion marker (high reddish/pink slab at z >= 0.105 m inside handover zone)
        m_hum = (z_map >= 0.095) & (z_map <= 0.21) & ((H <= 8) | (H >= 165)) & (S >= 85) & (V >= max(100, color_v_min - 10))
        d_hum = _extract_largest_blob(m_hum, int(60 * scale_px), int(3500 * scale_px), "human_hand_zone", int(400 * scale_px))
        human_in_zone = d_hum is not None

        # Draw perception overlay on RGB for judge demonstrator
        annotated = obs_rgb.copy()
        for eid, det in objects.items():
            x1, y1, x2, y2 = det.bbox_px
            col = (16, 220, 130) if det.confidence >= 0.65 else (255, 160, 20)
            cv2.rectangle(annotated, (x1, y1), (x2, y2), col, 2)
            lbl = f"{eid.replace('vnpt_', '')} {int(det.confidence*100)}%"
            cv2.putText(annotated, lbl, (x1, max(12, y1 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.34, col, 1, cv2.LINE_AA)
        for tid, tr in (("tray_red", t_red), ("tray_blue", t_blue)):
            if tr is not None:
                x1, y1, x2, y2 = tr.bbox_px
                col = (248, 80, 80) if tid == "tray_red" else (70, 160, 255)
                cv2.rectangle(annotated, (x1, y1), (x2, y2), col, 1)
                cv2.putText(annotated, tid, (x1, max(12, y1 - 3)), cv2.FONT_HERSHEY_SIMPLEX, 0.32, col, 1, cv2.LINE_AA)
        if d_obs is not None:
            x1, y1, x2, y2 = d_obs.bbox_px
            cv2.rectangle(annotated, (x1, y1), (x2, y2), (255, 110, 20), 2)
            cv2.putText(annotated, "OBSTACLE", (x1, max(12, y1 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.36, (255, 110, 20), 1, cv2.LINE_AA)
        if d_hum is not None:
            x1, y1, x2, y2 = d_hum.bbox_px
            cv2.rectangle(annotated, (x1, y1), (x2, y2), (255, 40, 80), 2)
            cv2.putText(annotated, "HUMAN ZONE!", (x1, max(12, y1 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (255, 40, 80), 1, cv2.LINE_AA)

        return {
            "source": "RGB_CAMERA_PERCEPTION",
            "objects": {k: v.to_dict() for k, v in objects.items()},
            "trays": trays,
            "obstacle_xyz": obstacle_xyz,
            "human_hand_in_zone": human_in_zone,
            "annotated_rgb": annotated,
            "mean_confidence": round(
                float(np.mean([v.confidence for v in objects.values()])) if objects else 0.0, 3
            ),
            "distractor_rejected_count": distractor_rejected_count,
            "illumination_gain": [round(float(g), 3) for g in gain],
            "camera_health": {
                "frame_hash": frame_hash,
                "frame_frozen_count": int(self._frame_frozen_count),
                "frame_frozen": bool(self._frame_frozen_count >= 3),
                "border_shifted": border_shifted,
            },
        }

    def evaluate_localization_error(self, det_result: dict[str, Any], gt_state: dict[str, Any]) -> dict[str, Any]:
        """Measures RGB-D localization accuracy (mm & deg) against privileged ground truth."""
        errors_mm: dict[str, float] = {}
        gt_objs = gt_state.get("objects", {})
        for eid, det in det_result.get("objects", {}).items():
            if eid in gt_objs:
                gp = np.asarray(gt_objs[eid]["pos_xyz"][:2], dtype=np.float64)
                dp = np.asarray(det["pos_xyz"][:2], dtype=np.float64)
                errors_mm[eid] = round(float(np.linalg.norm(gp - dp) * 1000.0), 2)
        return {
            "per_object_xy_err_mm": errors_mm,
            "mean_xy_err_mm": round(float(np.mean(list(errors_mm.values()))), 2) if errors_mm else 999.0,
            "detected_count": len(det_result.get("objects", {})),
            "gt_count": len(gt_objs),
        }
