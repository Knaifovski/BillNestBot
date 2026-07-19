from __future__ import annotations

import aiosqlite

from bot.config import DB_PATH


async def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                is_configured INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS meters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                meter_type TEXT NOT NULL,
                last_reading INTEGER NOT NULL,
                unit_cost REAL NOT NULL,
                sort_order INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
            """
        )
        await db.commit()
    await _migrate_meters_table()


async def _migrate_meters_table() -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='meters'"
        )
        row = await cursor.fetchone()
        if not row or not row[0]:
            return

        ddl = row[0]
        needs_migration = "UNIQUE(user_id, meter_type)" in ddl or "sort_order" not in ddl
        if not needs_migration:
            return

        await db.execute("ALTER TABLE meters RENAME TO meters_old")
        await db.execute(
            """
            CREATE TABLE meters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                meter_type TEXT NOT NULL,
                last_reading INTEGER NOT NULL,
                unit_cost REAL NOT NULL,
                sort_order INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
            """
        )
        await db.execute(
            """
            INSERT INTO meters (id, user_id, meter_type, last_reading, unit_cost, sort_order)
            SELECT id, user_id, meter_type, last_reading, unit_cost, 0
            FROM meters_old
            """
        )
        await db.execute("DROP TABLE meters_old")
        await db.commit()


async def user_is_configured(user_id: int) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT is_configured FROM users WHERE user_id = ?",
            (user_id,),
        )
        row = await cursor.fetchone()
        return bool(row and row[0])


async def ensure_user(user_id: int) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO users (user_id, is_configured) VALUES (?, 0)",
            (user_id,),
        )
        await db.commit()


async def reset_user(user_id: int) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM meters WHERE user_id = ?", (user_id,))
        await db.execute(
            "UPDATE users SET is_configured = 0 WHERE user_id = ?",
            (user_id,),
        )
        await db.commit()


async def save_user_meters(
    user_id: int,
    meter_types: list[str],
    readings: list[int],
    costs_by_type: dict[str, float],
) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM meters WHERE user_id = ?", (user_id,))
        for index, meter_type in enumerate(meter_types):
            await db.execute(
                """
                INSERT INTO meters (user_id, meter_type, last_reading, unit_cost, sort_order)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    meter_type,
                    readings[index],
                    costs_by_type[meter_type],
                    index,
                ),
            )
        await db.commit()


async def finish_setup(user_id: int) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE users SET is_configured = 1 WHERE user_id = ?",
            (user_id,),
        )
        await db.commit()


async def get_user_meters(user_id: int) -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            """
            SELECT id, meter_type, last_reading, unit_cost, sort_order
            FROM meters
            WHERE user_id = ?
            ORDER BY sort_order, id
            """,
            (user_id,),
        )
        rows = await cursor.fetchall()
        return [dict(row) for row in rows]


async def update_meter_reading(meter_id: int, new_reading: int) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE meters SET last_reading = ? WHERE id = ?",
            (new_reading, meter_id),
        )
        await db.commit()


async def update_unit_cost(user_id: int, meter_type: str, unit_cost: float) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            UPDATE meters
            SET unit_cost = ?
            WHERE user_id = ? AND meter_type = ?
            """,
            (unit_cost, user_id, meter_type),
        )
        await db.commit()
