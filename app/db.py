"""SQLite: objectes, monedes i historial de la party."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Iterator

from app.logic import Coins, InputError
from app.settings import Settings

# Pesos i preus mundans: taula d'equipament del SRD 5.2 (2024).
# L'amulet és un exemple inventat, no un objecte del llibre.
SEED_ITEMS: tuple[dict, ...] = (
    {
        "name": "Poció de curació",
        "quantity": 3,
        "weight_lb": Decimal("0.50"),
        "value_gp": Decimal("50.00"),
        "notes": "Cura 2d4 + 2 punts de vida.",
        "is_magic": True,
        "requires_attunement": False,
    },
    {
        "name": "Corda (50 peus)",
        "quantity": 1,
        "weight_lb": Decimal("5.00"),
        "value_gp": Decimal("1.00"),
        "notes": "Cànem, uns 50 peus.",
        "is_magic": False,
        "requires_attunement": False,
    },
    {
        "name": "Torxa",
        "quantity": 6,
        "weight_lb": Decimal("1.00"),
        "value_gp": Decimal("0.01"),
        "notes": "",
        "is_magic": False,
        "requires_attunement": False,
    },
    {
        "name": "Racions (1 dia)",
        "quantity": 10,
        "weight_lb": Decimal("2.00"),
        "value_gp": Decimal("0.50"),
        "notes": "",
        "is_magic": False,
        "requires_attunement": False,
    },
    {
        "name": "Oli",
        "quantity": 2,
        "weight_lb": Decimal("1.00"),
        "value_gp": Decimal("0.10"),
        "notes": "Un flascó cadascun.",
        "is_magic": False,
        "requires_attunement": False,
    },
    {
        "name": "Amulet sense identificar",
        "quantity": 1,
        "weight_lb": Decimal("0.10"),
        "value_gp": Decimal("0.00"),
        "notes": "El mag encara no l'ha identificat. Sembla que demana sintonia.",
        "is_magic": True,
        "requires_attunement": True,
    },
)

SEED_COINS = Coins(cp=15, sp=22, ep=4, gp=36, pp=1)

SCHEMA_STATEMENTS = (
    """
    CREATE TABLE IF NOT EXISTS items (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        quantity INTEGER NOT NULL CHECK (quantity > 0),
        weight_lb TEXT NOT NULL,
        value_gp TEXT NOT NULL,
        notes TEXT NOT NULL DEFAULT '',
        is_magic INTEGER NOT NULL DEFAULT 0 CHECK (is_magic IN (0, 1)),
        requires_attunement INTEGER NOT NULL DEFAULT 0 CHECK (requires_attunement IN (0, 1)),
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS coins (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        cp INTEGER NOT NULL CHECK (cp >= 0),
        sp INTEGER NOT NULL CHECK (sp >= 0),
        ep INTEGER NOT NULL CHECK (ep >= 0),
        gp INTEGER NOT NULL CHECK (gp >= 0),
        pp INTEGER NOT NULL CHECK (pp >= 0)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS history (
        id INTEGER PRIMARY KEY,
        created_at TEXT NOT NULL,
        actor TEXT NOT NULL DEFAULT '',
        summary TEXT NOT NULL
    )
    """,
)


@dataclass(frozen=True)
class Item:
    id: int
    name: str
    quantity: int
    weight_lb: Decimal
    value_gp: Decimal
    notes: str
    is_magic: bool
    requires_attunement: bool
    updated_at: str


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def decimal_text(value: Decimal) -> str:
    quantized = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{quantized:.2f}"


def connect(settings: Settings) -> sqlite3.Connection:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(settings.db_path, timeout=5, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    conn.execute(f"PRAGMA journal_mode = {settings.journal}")
    return conn


@contextmanager
def session(settings: Settings) -> Iterator[sqlite3.Connection]:
    # BEGIN IMMEDIATE so two phones cannot overwrite the same stack.
    conn = connect(settings)
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            yield conn
            conn.execute("COMMIT")
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            raise
    finally:
        conn.close()


def init_db(settings: Settings) -> None:
    conn = connect(settings)
    try:
        for statement in SCHEMA_STATEMENTS:
            conn.execute(statement)
        exists = conn.execute("SELECT id FROM coins WHERE id = 1").fetchone()
        if exists is not None:
            return
        conn.execute("BEGIN IMMEDIATE")
        try:
            if settings.seed:
                seed_example(conn)
            else:
                insert_coins(conn, Coins())
            conn.execute("COMMIT")
        except Exception:
            try:
                conn.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            raise
    finally:
        conn.close()


def seed_example(conn: sqlite3.Connection) -> None:
    insert_coins(conn, SEED_COINS)
    for item in SEED_ITEMS:
        insert_item(conn, **item)
    add_history(conn, "", "Inventari d'exemple de la temporada.")


def insert_coins(conn: sqlite3.Connection, coins: Coins) -> None:
    conn.execute(
        "INSERT INTO coins (id, cp, sp, ep, gp, pp) VALUES (1, ?, ?, ?, ?, ?)",
        (coins.cp, coins.sp, coins.ep, coins.gp, coins.pp),
    )


def _item_from_row(row: sqlite3.Row) -> Item:
    return Item(
        id=int(row["id"]),
        name=row["name"],
        quantity=int(row["quantity"]),
        weight_lb=Decimal(row["weight_lb"]),
        value_gp=Decimal(row["value_gp"]),
        notes=row["notes"],
        is_magic=bool(row["is_magic"]),
        requires_attunement=bool(row["requires_attunement"]),
        updated_at=row["updated_at"],
    )


def list_items(conn: sqlite3.Connection) -> list[Item]:
    rows = conn.execute(
        "SELECT * FROM items ORDER BY name COLLATE NOCASE, id"
    ).fetchall()
    return [_item_from_row(row) for row in rows]


def get_item(conn: sqlite3.Connection, item_id: int) -> Item | None:
    row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    if row is None:
        return None
    return _item_from_row(row)


def insert_item(
    conn: sqlite3.Connection,
    *,
    name: str,
    quantity: int,
    weight_lb: Decimal,
    value_gp: Decimal,
    notes: str,
    is_magic: bool,
    requires_attunement: bool,
) -> int:
    cursor = conn.execute(
        """
        INSERT INTO items (
            name, quantity, weight_lb, value_gp, notes,
            is_magic, requires_attunement, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            name,
            quantity,
            decimal_text(weight_lb),
            decimal_text(value_gp),
            notes,
            int(is_magic),
            int(requires_attunement),
            now_iso(),
        ),
    )
    return int(cursor.lastrowid)


def update_item(
    conn: sqlite3.Connection,
    item_id: int,
    *,
    name: str,
    quantity: int,
    weight_lb: Decimal,
    value_gp: Decimal,
    notes: str,
    is_magic: bool,
    requires_attunement: bool,
) -> None:
    conn.execute(
        """
        UPDATE items
        SET name = ?, quantity = ?, weight_lb = ?, value_gp = ?, notes = ?,
            is_magic = ?, requires_attunement = ?, updated_at = ?
        WHERE id = ?
        """,
        (
            name,
            quantity,
            decimal_text(weight_lb),
            decimal_text(value_gp),
            notes,
            int(is_magic),
            int(requires_attunement),
            now_iso(),
            item_id,
        ),
    )


def delete_item(conn: sqlite3.Connection, item_id: int) -> None:
    conn.execute("DELETE FROM items WHERE id = ?", (item_id,))


def apply_take(conn: sqlite3.Connection, item: Item, amount: int) -> int:
    if amount == item.quantity:
        cursor = conn.execute(
            "DELETE FROM items WHERE id = ? AND quantity = ?",
            (item.id, item.quantity),
        )
        if cursor.rowcount != 1:
            raise InputError("Algú altre ha modificat aquest objecte. Actualitza la pàgina.")
        return 0
    cursor = conn.execute(
        """
        UPDATE items
        SET quantity = quantity - ?, updated_at = ?
        WHERE id = ? AND quantity = ?
        """,
        (amount, now_iso(), item.id, item.quantity),
    )
    if cursor.rowcount != 1:
        raise InputError("Algú altre ha modificat aquest objecte. Actualitza la pàgina.")
    return item.quantity - amount


def get_coins(conn: sqlite3.Connection) -> Coins:
    row = conn.execute("SELECT cp, sp, ep, gp, pp FROM coins WHERE id = 1").fetchone()
    if row is None:
        raise RuntimeError("Falten les monedes de la party.")
    return Coins(
        cp=int(row["cp"]),
        sp=int(row["sp"]),
        ep=int(row["ep"]),
        gp=int(row["gp"]),
        pp=int(row["pp"]),
    )


def set_coins(conn: sqlite3.Connection, coins: Coins) -> None:
    conn.execute(
        "UPDATE coins SET cp = ?, sp = ?, ep = ?, gp = ?, pp = ? WHERE id = 1",
        (coins.cp, coins.sp, coins.ep, coins.gp, coins.pp),
    )


def add_history(conn: sqlite3.Connection, actor: str, summary: str) -> None:
    conn.execute(
        "INSERT INTO history (created_at, actor, summary) VALUES (?, ?, ?)",
        (now_iso(), actor, summary),
    )


def list_history(conn: sqlite3.Connection, limit: int = 300) -> list[dict[str, str]]:
    rows = conn.execute(
        """
        SELECT created_at, actor, summary
        FROM history
        ORDER BY id DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    return [
        {
            "created_at": row["created_at"],
            "actor": row["actor"],
            "summary": row["summary"],
        }
        for row in rows
    ]
