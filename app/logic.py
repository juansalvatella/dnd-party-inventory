"""Regles de monedes i d'objectes de la party.

Canvi 5e (2024): 1 PP = 10 GP, 1 GP = 2 EP = 10 SP = 100 CP.
Pes: 50 monedes = 1 lb, sigui quin sigui el metall.
El repartiment passa tot a coure, divideix entre N i deixa el romanent.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


class InputError(ValueError):
    """Valor d'un formulari que no es pot desar."""


@dataclass(frozen=True)
class Coins:
    cp: int = 0
    sp: int = 0
    ep: int = 0
    gp: int = 0
    pp: int = 0

    def __post_init__(self) -> None:
        for name in ("cp", "sp", "ep", "gp", "pp"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise InputError(
                    "Les monedes han de ser enters iguals o més grans que zero."
                )

    @property
    def copper(self) -> int:
        return (
            self.cp
            + self.sp * 10
            + self.ep * 50
            + self.gp * 100
            + self.pp * 1000
        )

    @property
    def count(self) -> int:
        return self.cp + self.sp + self.ep + self.gp + self.pp

    @classmethod
    def from_copper(cls, copper: int, *, use_electrum: bool = True) -> Coins:
        if isinstance(copper, bool) or not isinstance(copper, int) or copper < 0:
            raise InputError("El valor en coure no és vàlid.")
        pp, remainder = divmod(copper, 1000)
        gp, remainder = divmod(remainder, 100)
        if use_electrum:
            ep, remainder = divmod(remainder, 50)
        else:
            ep = 0
        sp, remainder = divmod(remainder, 10)
        return cls(cp=remainder, sp=sp, ep=ep, gp=gp, pp=pp)


@dataclass(frozen=True)
class Split:
    players: int
    each: Coins
    remainder: Coins


def total_gp(coins: Coins) -> Decimal:
    return Decimal(coins.copper) / Decimal(100)


def coin_weight_lb(coins: Coins) -> Decimal:
    return Decimal(coins.count) / Decimal(50)


def format_amount(value: Decimal) -> str:
    quantized = Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    negative = quantized < 0
    quantized = abs(quantized)
    whole, frac = f"{quantized:.2f}".split(".")
    pieces: list[str] = []
    while whole:
        pieces.append(whole[-3:])
        whole = whole[:-3]
    grouped = ".".join(reversed(pieces))
    frac = frac.rstrip("0")
    body = f"{grouped},{frac}" if frac else grouped
    return f"-{body}" if negative else body


def format_coins(coins: Coins) -> str:
    parts = [
        (coins.pp, "PP"),
        (coins.gp, "GP"),
        (coins.ep, "EP"),
        (coins.sp, "SP"),
        (coins.cp, "CP"),
    ]
    text = ", ".join(f"{amount} {label}" for amount, label in parts if amount)
    return text or "cap moneda"


def coins_token(coins: Coins) -> str:
    return f"{coins.cp},{coins.sp},{coins.ep},{coins.gp},{coins.pp}"


def split_coins(coins: Coins, players: int, *, use_electrum: bool = True) -> Split:
    if isinstance(players, bool) or not isinstance(players, int) or not 1 <= players <= 20:
        raise InputError("El nombre de jugadors ha de ser un enter entre 1 i 20.")
    if coins.copper == 0:
        raise InputError("No hi ha monedes per repartir.")
    each_copper = coins.copper // players
    if each_copper == 0:
        raise InputError("No hi ha prou monedes perquè cada jugador en rebi.")
    remainder_copper = coins.copper - each_copper * players
    return Split(
        players=players,
        each=Coins.from_copper(each_copper, use_electrum=use_electrum),
        remainder=Coins.from_copper(remainder_copper, use_electrum=use_electrum),
    )


def normalize_flags(is_magic: bool, requires_attunement: bool) -> tuple[bool, bool]:
    if requires_attunement:
        return True, True
    return bool(is_magic), False


def parse_decimal(raw: str, label: str) -> Decimal:
    text = (raw or "").strip().replace(" ", "").replace(",", ".")
    if text == "":
        return Decimal("0.00")
    try:
        value = Decimal(text)
    except InvalidOperation as exc:
        raise InputError(f"{label} no és un nombre vàlid.") from exc
    if not value.is_finite():
        raise InputError(f"{label} no és un nombre vàlid.")
    if value < 0:
        raise InputError(f"{label} no pot ser negatiu.")
    if value > Decimal("1000000"):
        raise InputError(f"{label} és massa gran.")
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def parse_int(
    raw: str,
    *,
    minimum: int,
    maximum: int,
    message: str,
    blank: int | None = None,
) -> int:
    text = (raw or "").strip()
    if text == "" and blank is not None:
        return blank
    if not text.isdigit() or len(text) > 7:
        raise InputError(message)
    value = int(text, 10)
    if value < minimum or value > maximum:
        raise InputError(message)
    return value


def parse_name(raw: str) -> str:
    name = " ".join((raw or "").split())
    if not name:
        raise InputError("Cal un nom.")
    if len(name) > 80:
        raise InputError("El nom és massa llarg (màxim 80 caràcters).")
    return name


def parse_notes(raw: str) -> str:
    notes = (raw or "").replace("\r\n", "\n").strip()
    if len(notes) > 500:
        raise InputError("Les notes són massa llargues (màxim 500 caràcters).")
    return notes


def parse_actor(raw: str) -> str:
    actor = " ".join((raw or "").split())
    if len(actor) > 80:
        raise InputError("El nom és massa llarg (màxim 80 caràcters).")
    return actor
