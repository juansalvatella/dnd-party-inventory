"""Regles de monedes, pes i frases de l'historial."""

from datetime import timezone
from decimal import Decimal

import pytest

from app.db import SEED_COINS
from app.logic import (
    Coins,
    InputError,
    coin_weight_lb,
    format_amount,
    format_coins,
    normalize_flags,
    parse_decimal,
    split_coins,
    total_gp,
)
from app.text import describe_changes, format_when, summary_split, summary_take


class Bag:
    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)


def test_exchange_rates_and_seed_purse():
    assert Coins(gp=1).copper == 100
    assert Coins(sp=1).copper == 10
    assert Coins(ep=1).copper == 50
    assert Coins(pp=1).copper == 1000
    assert total_gp(Coins(pp=1, gp=1, ep=1, sp=1, cp=1)) == Decimal("11.61")
    assert SEED_COINS.copper == 5035
    assert total_gp(SEED_COINS) == Decimal("50.35")
    assert format_amount(total_gp(SEED_COINS)) == "50,35"


def test_fifty_coins_weigh_one_pound():
    assert coin_weight_lb(Coins(gp=50)) == Decimal("1")
    assert coin_weight_lb(Coins(cp=49)) == Decimal("0.98")
    assert coin_weight_lb(SEED_COINS) == Decimal("1.56")


def test_format_amount_uses_catalan_separators():
    assert format_amount(Decimal("0")) == "0"
    assert format_amount(Decimal("0.50")) == "0,5"
    assert format_amount(Decimal("0.10")) == "0,1"
    assert format_amount(Decimal("12.58")) == "12,58"
    assert format_amount(Decimal("1000.5")) == "1.000,5"
    assert format_amount(Decimal("-1.5")) == "-1,5"


def test_split_seed_purse_with_and_without_electrum():
    with_ep = split_coins(SEED_COINS, 4, use_electrum=True)
    assert with_ep.each == Coins(cp=8, sp=0, ep=1, gp=2, pp=1)
    assert with_ep.remainder == Coins(cp=3)
    assert with_ep.each.copper * 4 + with_ep.remainder.copper == SEED_COINS.copper

    without_ep = split_coins(SEED_COINS, 4, use_electrum=False)
    assert without_ep.each == Coins(cp=8, sp=5, ep=0, gp=2, pp=1)
    assert without_ep.remainder == Coins(cp=3)
    assert without_ep.each.copper * 4 + without_ep.remainder.copper == SEED_COINS.copper
    assert "1 EP" not in format_coins(without_ep.each)


def test_split_exact_and_rejects_unfair_or_empty():
    exact = split_coins(Coins(gp=10), 2)
    assert exact.each == Coins(gp=5)
    assert exact.remainder == Coins()
    assert format_coins(exact.remainder) == "cap moneda"
    with pytest.raises(InputError):
        split_coins(Coins(), 4)
    with pytest.raises(InputError):
        split_coins(Coins(cp=3), 4)
    with pytest.raises(InputError):
        split_coins(Coins(gp=1), 0)
    with pytest.raises(InputError):
        split_coins(Coins(gp=1), 21)


def test_from_copper_roundtrip_and_rejects_bad_coins():
    original = Coins(cp=3, sp=4, ep=1, gp=2, pp=1)
    assert Coins.from_copper(original.copper, use_electrum=True) == original
    with pytest.raises(InputError):
        Coins(cp=-1)
    with pytest.raises(InputError):
        Coins(cp=True)


def test_parse_decimal_accepts_comma_and_blank():
    assert parse_decimal("0,5", "El pes") == Decimal("0.50")
    assert parse_decimal("", "El pes") == Decimal("0.00")
    with pytest.raises(InputError, match="negatiu"):
        parse_decimal("-1", "El pes")
    with pytest.raises(InputError, match="no és un nombre"):
        parse_decimal("una lliura", "El pes")


def test_attunement_implies_magic():
    assert normalize_flags(False, True) == (True, True)
    assert normalize_flags(True, False) == (True, False)
    assert normalize_flags(False, False) == (False, False)


def test_history_sentences_and_madrid_time():
    assert summary_take("Torxa", 2, 4) == "N'ha agafat 2 × Torxa. En queden 4."
    assert summary_take("Torxa", 1, 1) == "N'ha agafat 1 × Torxa. En queda 1."
    assert summary_take("Torxa", 6, 0) == "N'ha agafat 6 × Torxa. Ja no en queda."
    sentence = summary_split(4, Coins(cp=8, ep=1, gp=2, pp=1), Coins(cp=3))
    assert "Cadascú: 1 PP, 2 GP, 1 EP, 8 CP (12,58 GP)." in sentence
    assert "Romanent: 3 CP (0,03 GP)." in sentence
    assert format_when("2026-01-15T18:30:00+00:00") == "15 gen. 2026, 19:30"
    assert format_when("2026-07-15T12:00:00+00:00") == "15 jul. 2026, 14:00"
    assert timezone.utc is not None


def test_describe_changes_lists_only_what_moved():
    before = Bag(
        name="Torxa",
        quantity=6,
        weight_lb=Decimal("1.00"),
        value_gp=Decimal("0.01"),
        is_magic=False,
        requires_attunement=False,
        notes="",
    )
    same = Bag(**before.__dict__)
    assert describe_changes(before, same) == ""
    edited = Bag(**{**before.__dict__, "quantity": 4, "notes": "molles"})
    assert describe_changes(before, edited) == "quantitat 6 → 4, notes actualitzades"
