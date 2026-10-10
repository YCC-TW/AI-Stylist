import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

BACKEND = Path(__file__).resolve().parents[2]
WARDROBE_TABLES = ("clothing_items", "clothing_item_seasons", "clothing_item_occasions")
PROFILE_TABLES = {
    "user_profiles", "user_profile_preferred_colors",
    "user_profile_disliked_colors", "user_profile_common_occasions",
}


@pytest.mark.parametrize("existing", [False, True])
def test_migration_clean_and_existing_wardrobe(tmp_path, existing):
    database = tmp_path / "migration.db"
    env = {**os.environ, "AI_STYLIST_DATABASE_URL": f"sqlite:///{database.as_posix()}"}

    def alembic(*args):
        result = subprocess.run(
            [sys.executable, "-m", "alembic", *args], cwd=BACKEND, env=env,
            capture_output=True, text=True, check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        return result.stdout

    def wardrobe_snapshot():
        with sqlite3.connect(database) as db:
            return {table: db.execute(f"SELECT * FROM {table}").fetchall()
                    for table in WARDROBE_TABLES}

    before = None
    if existing:
        alembic("upgrade", "a17672abb3b8")
        with sqlite3.connect(database) as db:
            db.execute("""INSERT INTO clothing_items
                (id, name, category, primary_color, formality_level, image_path,
                 image_original_name, image_mime_type, image_size_bytes)
                VALUES (1, 'Keep this shirt', 'top', 'white', 3, 'existing.jpg',
                        'shirt.jpg', 'image/jpeg', 200)""")
            db.execute("INSERT INTO clothing_item_seasons VALUES (1, 'summer')")
            db.execute("INSERT INTO clothing_item_occasions VALUES (1, 'work')")
        before = wardrobe_snapshot()

    alembic("upgrade", "head")
    alembic("check")
    with sqlite3.connect(database) as db:
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert PROFILE_TABLES <= tables
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("INSERT INTO user_profiles (id) VALUES (1)")
        for table, value in (
            ("user_profile_preferred_colors", "navy"),
            ("user_profile_disliked_colors", "orange"),
            ("user_profile_common_occasions", "work"),
        ):
            db.execute(f"INSERT INTO {table} VALUES (1, ?)", (value,))
            with pytest.raises(sqlite3.IntegrityError):
                db.execute(f"INSERT INTO {table} VALUES (1, ?)", (value,))
            with pytest.raises(sqlite3.IntegrityError):
                db.execute(f"INSERT INTO {table} VALUES (1, 'not_an_enum')")
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("INSERT INTO user_profiles (id) VALUES (2)")
        db.execute("DELETE FROM user_profiles")
        for table in PROFILE_TABLES:
            assert db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0
    if existing:
        assert wardrobe_snapshot() == before
    alembic("downgrade", "a17672abb3b8")
    with sqlite3.connect(database) as db:
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert not (PROFILE_TABLES & tables)
    if existing:
        assert wardrobe_snapshot() == before
    alembic("upgrade", "head")
    alembic("check")
