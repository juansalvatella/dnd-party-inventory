"""Frases de l'historial, en català."""

from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from app.logic import Coins, format_amount, format_coins, total_gp

MADRID = ZoneInfo("Europe/Madrid")
MONTHS = (
    "gen.",
    "febr.",
    "març",
    "abr.",
    "maig",
    "juny",
    "jul.",
    "ag.",
    "set.",
    "oct.",
    "nov.",
    "des.",
)


def format_when(iso: str) -> str:
    moment = datetime.fromisoformat(iso)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    local = moment.astimezone(MADRID)
    return f"{local.day} {MONTHS[local.month - 1]} {local.year}, {local:%H:%M}"


def summary_add(name: str, quantity: int) -> str:
    return f"Ha afegit {quantity} × {name}."


def summary_edit(name: str, changes: str) -> str:
    return f"Ha actualitzat {name}: {changes}."


def summary_delete(name: str, quantity: int) -> str:
    return f"Ha eliminat {quantity} × {name}."


def summary_take(name: str, amount: int, left: int) -> str:
    if left <= 0:
        return f"N'ha agafat {amount} × {name}. Ja no en queda."
    if left == 1:
        return f"N'ha agafat {amount} × {name}. En queda 1."
    return f"N'ha agafat {amount} × {name}. En queden {left}."


def summary_coins(old: Coins, new: Coins) -> str:
    return (
        f"Ha canviat les monedes de {format_coins(old)} a {format_coins(new)} "
        f"({format_amount(total_gp(new))} GP)."
    )


def summary_split(players: int, each: Coins, remainder: Coins) -> str:
    return (
        f"Ha repartit les monedes entre {players} jugadors. "
        f"Cadascú: {format_coins(each)} ({format_amount(total_gp(each))} GP). "
        f"Romanent: {format_coins(remainder)} ({format_amount(total_gp(remainder))} GP)."
    )


def describe_changes(before, after) -> str:
    parts: list[str] = []
    if before.name != after.name:
        parts.append(f"nom «{before.name}» → «{after.name}»")
    if before.quantity != after.quantity:
        parts.append(f"quantitat {before.quantity} → {after.quantity}")
    if before.weight_lb != after.weight_lb:
        parts.append(
            f"pes {format_amount(before.weight_lb)} → {format_amount(after.weight_lb)} lb"
        )
    if before.value_gp != after.value_gp:
        parts.append(
            f"valor {format_amount(before.value_gp)} → {format_amount(after.value_gp)} GP"
        )
    if before.is_magic != after.is_magic:
        parts.append("ara és màgic" if after.is_magic else "ja no és màgic")
    if before.requires_attunement != after.requires_attunement:
        parts.append(
            "ara requereix sintonia" if after.requires_attunement else "ja no requereix sintonia"
        )
    if before.notes != after.notes:
        parts.append("notes actualitzades")
    return ", ".join(parts)
