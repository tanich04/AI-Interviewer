from __future__ import annotations


def face_presence_ratio(face_visible_seconds: float, total_visible_seconds: float) -> float:
    if total_visible_seconds <= 0:
        return 0.5
    return min(1.0, face_visible_seconds / total_visible_seconds)


def webcam_score(webcam_on: bool) -> float:
    return 1.0 if webcam_on else 0.25


def screen_share_score(screen_share_on: bool) -> float:
    return 0.7 if screen_share_on else 0.4
