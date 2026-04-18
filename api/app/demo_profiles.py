"""Helpers for making demo users look human in the UI."""
from __future__ import annotations

import re
from typing import Any, Mapping

DEMO_FIRST_NAMES = [
    "Ava",
    "Noah",
    "Mia",
    "Liam",
    "Zoe",
    "Ethan",
    "Layla",
    "Mason",
    "Aria",
    "Lucas",
    "Nora",
    "Elijah",
    "Ruby",
    "Leo",
    "Isla",
    "Owen",
]

DEMO_LAST_NAMES = [
    "Brooks",
    "Nguyen",
    "Patel",
    "Rivera",
    "Bennett",
    "Kim",
    "Turner",
    "Hayes",
    "Foster",
    "Simmons",
    "Reed",
    "Cruz",
    "Parker",
    "Bailey",
    "Morales",
    "Diaz",
]

DEMO_PATIENT_RE = re.compile(r"^(?:knot-)?demo-patient-(\d+)$")


def demo_name(index: int) -> str:
    first = DEMO_FIRST_NAMES[index % len(DEMO_FIRST_NAMES)]
    last = DEMO_LAST_NAMES[(index // len(DEMO_FIRST_NAMES)) % len(DEMO_LAST_NAMES)]
    return f"{first} {last}"


def _demo_index(value: str | None) -> int | None:
    if not value:
        return None
    local_part = value.split("@", 1)[0]
    match = DEMO_PATIENT_RE.match(local_part)
    return int(match.group(1)) if match else None


def _titleize(value: str) -> str:
    cleaned = re.sub(r"[_\-.]+", " ", value).strip()
    words = [word for word in cleaned.split() if word]
    return " ".join(word.capitalize() for word in words)


def display_name(
    profile: Mapping[str, Any] | None = None,
    *,
    email: str | None = None,
    clerk_user_id: str | None = None,
    user_id: int | None = None,
) -> str:
    profile = profile or {}
    for key in ("full_name", "name", "display_name"):
        value = profile.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()

    first_name = profile.get("first_name")
    last_name = profile.get("last_name")
    if isinstance(first_name, str) and first_name.strip():
        if isinstance(last_name, str) and last_name.strip():
            return f"{first_name.strip()} {last_name.strip()}"
        return first_name.strip()

    demo_index = _demo_index(clerk_user_id)
    if demo_index is None:
        demo_index = _demo_index(email)
    if demo_index is not None:
        return demo_name(demo_index)

    if email:
        titled = _titleize(email.split("@", 1)[0])
        if titled:
            return titled

    if clerk_user_id:
        titled = _titleize(clerk_user_id)
        if titled:
            return titled

    if user_id is not None:
        return f"Member {user_id}"
    return "Unknown member"
