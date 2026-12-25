"""Hình học phẳng dùng chung: góc quay và hộp xoay trên mặt bàn."""

from __future__ import annotations

import math

import numpy as np


def wrap_half_turn(a: float) -> float:
    """Kiện đối xứng 180° nên quy góc về (-90°, 90°]."""
    return (a + math.pi / 2) % math.pi - math.pi / 2


def in_frame(delta: np.ndarray, yaw: float) -> tuple[float, float]:
    """Đổi độ lệch trên mặt bàn sang (dọc, ngang) theo hướng `yaw`."""
    c, s = math.cos(yaw), math.sin(yaw)
    return float(c * delta[0] + s * delta[1]), float(-s * delta[0] + c * delta[1])


def from_frame(along: float, across: float, yaw: float) -> np.ndarray:
    """Ngược của `in_frame`."""
    c, s = math.cos(yaw), math.sin(yaw)
    return np.array([c * along - s * across, s * along + c * across])


def boxes_touch(p: np.ndarray, yaw_p: float, half_p: tuple[float, float], q: np.ndarray, yaw_q: float, half_q: tuple[float, float]) -> bool:
    """Hai hình chữ nhật xoay có chồng nhau không (định lý trục phân tách). `half` = (nửa dọc, nửa ngang)."""
    delta = np.asarray(q, dtype=float)[:2] - np.asarray(p, dtype=float)[:2]
    turn = yaw_q - yaw_p
    c, s = abs(math.cos(turn)), abs(math.sin(turn))
    along, across = in_frame(delta, yaw_p)
    if abs(along) > half_p[0] + c * half_q[0] + s * half_q[1] or abs(across) > half_p[1] + s * half_q[0] + c * half_q[1]:
        return False
    along, across = in_frame(delta, yaw_q)
    return abs(along) <= half_q[0] + c * half_p[0] + s * half_p[1] and abs(across) <= half_q[1] + s * half_p[0] + c * half_p[1]
