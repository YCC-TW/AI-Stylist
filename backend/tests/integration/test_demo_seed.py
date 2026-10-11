import hashlib
import os
from pathlib import Path
import sqlite3
import subprocess

from PIL import Image
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.models.clothing_item import ClothingItem
from app.schemas.clothing_item import ClothingItemRead
from app.schemas.user_profile import UserProfileRead
from app.services.image_storage import ImageStorage
from app.services.user_profile import get_profile
from scripts import seed_demo_data as demo
from scripts.evaluate_recommender import build_wardrobe, load_dataset


@pytest.fixture
def isolated_backend(tmp_path, monkeypatch):
    backend = tmp_path / "backend"
    (backend / "data").mkdir(parents=True)
    monkeypatch.setattr(demo, "BACKEND", backend)
    return backend


def test_default_targets_are_dedicated_demo_paths(isolated_backend):
    root = isolated_backend / "data/demo"
    assert demo.validate_demo_paths(root / "ai_stylist_demo.db", root / "uploads") == root


@pytest.mark.parametrize("database,uploads", [
    ("data/ai_stylist.db", "data/uploads"),
    ("data/demo/wrong.db", "data/demo/uploads"),
    ("data/demo/ai_stylist_demo.db", "data/uploads"),
    ("data/demo/../ai_stylist.db", "data/demo/uploads"),
    ("data/demo-other/ai_stylist_demo.db", "data/demo-other/uploads"),
])
def test_non_demo_paths_refused(isolated_backend, database, uploads):
    with pytest.raises(ValueError, match="Only the dedicated"):
        demo.validate_demo_paths(isolated_backend / database, isolated_backend / uploads)


@pytest.mark.parametrize("entry", ["unknown.txt", "uploads/nested", "ai_stylist_demo.db-wal"])
def test_unknown_files_or_nested_uploads_refused(isolated_backend, entry):
    root = isolated_backend / "data/demo"
    target = root / entry
    target.parent.mkdir(parents=True)
    target.write_text("must remain")
    with pytest.raises(ValueError):
        demo.seed_demo(reset=True)
    assert target.read_text() == "must remain"


def test_unmarked_database_is_never_adopted_or_reset(isolated_backend):
    root = isolated_backend / "data/demo"
    root.mkdir()
    database = root / "ai_stylist_demo.db"
    database.write_bytes(b"do not delete")
    with pytest.raises(ValueError, match="not marked"):
        demo.seed_demo(reset=True)
    assert database.read_bytes() == b"do not delete"


def test_hard_link_to_real_database_refused(isolated_backend):
    normal = isolated_backend / "data/ai_stylist.db"
    normal.write_bytes(b"private wardrobe")
    root = isolated_backend / "data/demo"
    root.mkdir()
    os.link(normal, root / "ai_stylist_demo.db")
    with pytest.raises(ValueError, match="hard-linked"):
        demo.seed_demo(reset=True)
    assert normal.read_bytes() == b"private wardrobe"


def test_redirected_upload_directory_refused(isolated_backend):
    root = isolated_backend / "data/demo"
    root.mkdir()
    target = isolated_backend / "data/uploads"
    target.mkdir()
    try:
        (root / "uploads").symlink_to(target, target_is_directory=True)
    except OSError:
        # Windows junctions exercise the same escape risk without requiring
        # the administrator/developer privilege needed for a real symlink.
        if os.name != "nt":
            raise
        linked = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(root / "uploads"), str(target)],
            capture_output=True, text=True,
        )
        assert linked.returncode == 0, linked.stderr
    with pytest.raises(ValueError, match="redirected"):
        demo.seed_demo(reset=True)


def test_placeholder_is_valid_supported_reproducible_png():
    with demo.placeholder_image("White Oxford Shirt", "white") as first:
        original = first.getvalue()
        with Image.open(first) as image:
            assert image.format == "PNG"
            assert image.size == (480, 320)
            image.verify()
    assert ImageStorage._validate_image(original) == "PNG"
    with demo.placeholder_image("White Oxford Shirt", "white") as repeated:
        assert repeated.getvalue() == original


def test_reset_keeps_images_when_database_commit_fails(isolated_backend, monkeypatch):
    seeded = demo.seed_demo()
    images = {path.name: path.read_bytes() for path in seeded["uploads"].iterdir()}

    def fail_commit(session):
        raise RuntimeError("Injected database failure")

    monkeypatch.setattr(demo.Session, "commit", fail_commit)
    with pytest.raises(RuntimeError, match="Injected database failure"):
        demo.seed_demo(reset=True)
    assert {path.name: path.read_bytes() for path in seeded["uploads"].iterdir()} == images
    with sqlite3.connect(seeded["database"]) as connection:
        assert connection.execute("SELECT count(*) FROM clothing_items").fetchone()[0] == 19


def test_seed_reset_profile_images_and_normal_database_unchanged(isolated_backend, monkeypatch):
    normal = isolated_backend / "data/ai_stylist.db"
    with sqlite3.connect(normal) as connection:
        connection.execute("CREATE TABLE sentinel (value TEXT)")
        connection.execute("INSERT INTO sentinel VALUES ('real wardrobe')")
    normal_uploads = isolated_backend / "data/uploads"
    normal_uploads.mkdir()
    private_image = normal_uploads / "keep.png"
    private_image.write_bytes(b"private image")
    before = hashlib.sha256(normal.read_bytes()).hexdigest()
    # Even hostile ambient configuration must not select normal development data.
    monkeypatch.setenv("AI_STYLIST_DATABASE_URL", f"sqlite:///{normal.as_posix()}")
    monkeypatch.setenv("AI_STYLIST_UPLOAD_DIRECTORY", str(normal_uploads))
    first = demo.seed_demo()
    database, uploads = first["database"], first["uploads"]
    first_files = {path.name for path in uploads.iterdir()}
    assert len(first_files) == 19
    with pytest.raises(ValueError, match="explicitly pass --reset"):
        demo.seed_demo()
    demo.seed_demo(reset=True)
    assert not first_files & {path.name for path in uploads.iterdir()}
    assert len(list(uploads.iterdir())) == 19
    engine = create_engine(f"sqlite:///{database.as_posix()}")
    try:
        with Session(engine) as session:
            items = list(session.scalars(select(ClothingItem).order_by(ClothingItem.id)))
            expected = sorted(build_wardrobe(load_dataset()).values(), key=lambda item: item.id)
            assert len(items) == len(expected) == 19
            for actual, fixture in zip(items, expected):
                validated = ClothingItemRead.model_validate(actual)
                assert validated.id == fixture.id
                assert validated.name == fixture.name
                assert set(validated.seasons) == set(fixture.seasons)
                assert set(validated.occasions) == set(fixture.occasions)
                with Image.open(database.parent / actual.image_path) as image:
                    assert image.format == "PNG"
                    image.verify()
            profile = UserProfileRead.model_validate(get_profile(session))
            assert profile.model_dump(exclude={"created_at", "updated_at"}) == (
                load_dataset().demo_profile.model_dump()
            )
        with sqlite3.connect(database) as connection:
            assert connection.execute("SELECT version_num FROM alembic_version").fetchone() == (
                "b28413d91c72",
            )
    finally:
        engine.dispose()
    assert hashlib.sha256(normal.read_bytes()).hexdigest() == before
    assert private_image.read_bytes() == b"private image"
