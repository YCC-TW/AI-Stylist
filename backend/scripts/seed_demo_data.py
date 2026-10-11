"""Seed only backend/data/demo; never use the configured development database."""
import argparse
from io import BytesIO
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

BACKEND = Path(__file__).resolve().parents[1]
MIGRATION_BACKEND = BACKEND
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from PIL import Image, ImageDraw, ImageFont
from sqlalchemy import create_engine, delete, event
from sqlalchemy.orm import Session

from app.models.clothing_item import ClothingItem
from app.models.user_profile import UserProfile
from app.schemas.clothing_item import ClothingItemCreate
from app.services.clothing_items import create_clothing_item
from app.services.image_storage import ImageStorage
from app.services.user_profile import save_profile
from scripts.evaluate_recommender import build_wardrobe, load_dataset

MARKER = ".ai-stylist-demo"
MARKER_CONTENT = "AI-Stylist isolated demo v1\n"


def reject_redirect(path: Path) -> None:
    """Reject symlinks/junctions and hard-linked files before touching demo state."""
    if not path.exists() and not path.is_symlink():
        return
    info = path.lstat()
    redirect_tags = {getattr(stat, "IO_REPARSE_TAG_SYMLINK", 0xA000000C),
                     getattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", 0xA0000003)}
    if path.is_symlink() or getattr(info, "st_reparse_tag", None) in redirect_tags:
        raise ValueError("Refusing redirected demo paths.")
    if path.is_file() and info.st_nlink != 1:
        raise ValueError("Refusing hard-linked demo files.")


def validate_demo_paths(database: Path, uploads: Path) -> Path:
    """Exact allowlist, not a substring check; CLI exposes no custom target paths."""
    expected_root = BACKEND.resolve() / "data" / "demo"
    expected_database = expected_root / "ai_stylist_demo.db"
    expected_uploads = expected_root / "uploads"
    if database != expected_database or uploads != expected_uploads:
        raise ValueError("Only the dedicated demo database/uploads are permitted.")
    for path in (expected_root.parent, expected_root, database, uploads,
                 expected_root / MARKER):
        reject_redirect(path)
    if database.resolve() != expected_database or uploads.resolve() != expected_uploads:
        raise ValueError("Demo paths resolve outside their exact allowed locations.")
    if expected_root.exists() and not expected_root.is_dir():
        raise ValueError("Demo root must be a directory.")
    if uploads.exists() and not uploads.is_dir():
        raise ValueError("Demo uploads must be a directory.")
    if database.exists() and not database.is_file():
        raise ValueError("Demo database must be a regular file.")
    # Fail closed on unknown files and active SQLite sidecars before any deletion.
    if expected_root.exists():
        if any(p.name not in {database.name, "uploads", MARKER} for p in expected_root.iterdir()):
            raise ValueError("Unknown files or SQLite sidecars in demo root; stop the demo server.")
    if uploads.exists():
        for path in uploads.iterdir():
            reject_redirect(path)
            if not path.is_file() or not re.fullmatch(r"[0-9a-f]{32}\.(png|jpg|webp)", path.name):
                raise ValueError("Unknown or nested demo upload; refusing reset.")
    return expected_root


def placeholder_image(name: str, color: str) -> BytesIO:
    """Original local PNG; no downloads, fonts, photos, or image-generation service."""
    palette = {"multicolor": "#c8b8d8"}
    with Image.new("RGB", (480, 320), palette.get(color, color)) as image:
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((15, 185, 465, 305), radius=12, fill="white", outline="black")
        font = ImageFont.load_default(size=20)
        draw.text((30, 205), name, fill="black", font=font)
        draw.text((30, 245), "AI-Stylist synthetic demo", fill="black", font=font)
        output = BytesIO()
        image.save(output, format="PNG")
    output.seek(0)
    return output


def migrate_demo(database: Path) -> None:
    # A fresh process prevents cached settings/.env from selecting a real database.
    environment = {**os.environ,
                   "AI_STYLIST_DATABASE_URL": f"sqlite:///{database.as_posix()}",
                   "AI_STYLIST_UPLOAD_DIRECTORY": str(database.parent / "uploads"),
                   "AI_STYLIST_OPENAI_API_KEY": ""}
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"],
                   cwd=MIGRATION_BACKEND, env=environment, check=True)


def seed_demo(*, reset: bool = False) -> dict:
    data = load_dataset()  # Validate all fixtures before changing anything.
    root = BACKEND.resolve() / "data" / "demo"
    database, uploads = root / "ai_stylist_demo.db", root / "uploads"
    validate_demo_paths(database, uploads)
    marker = root / MARKER
    existing = database.exists() or uploads.exists() or marker.exists()
    if existing and (not marker.is_file() or marker.read_text(encoding="utf-8") != MARKER_CONTENT):
        raise ValueError("Existing demo location is not marked as owned by this seeder.")
    if existing and not reset:
        raise ValueError("Demo already exists. Stop its server and explicitly pass --reset.")
    root.mkdir(parents=True, exist_ok=True)
    if not marker.exists():
        with marker.open("x", encoding="utf-8") as output:
            output.write(MARKER_CONTENT)
    migrate_demo(database)
    engine = create_engine(f"sqlite:///{database.as_posix()}")
    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
    storage = ImageStorage(uploads, max_size_bytes=10 * 1024 * 1024)
    try:
        with Session(engine) as session:
            if reset:
                validate_demo_paths(database, uploads)
                session.execute(delete(ClothingItem))
                session.execute(delete(UserProfile))
                session.commit()
                # Database deletion is authoritative. Cleanup follows the commit.
                # Flat, fully checked files only: no recursive deletion.
                if uploads.exists():
                    for path in uploads.iterdir():
                        reject_redirect(path)
                        path.unlink()
            records = build_wardrobe(data)
            for record in sorted(records.values(), key=lambda item: item.id):
                values = {field: getattr(record, field) for field in ClothingItemCreate.model_fields}
                with placeholder_image(record.name, record.primary_color) as image:
                    created = create_clothing_item(
                        session, ClothingItemCreate(**values), image,
                        record.image_original_name, storage,
                    )
                if created.id != record.id:
                    raise RuntimeError("Demo ID sequence differs from the fixture; reset required.")
            save_profile(session, data.demo_profile)
    finally:
        engine.dispose()
    return {"item_count": len(data.items), "database": database, "uploads": uploads,
            "profile": data.demo_profile.model_dump(mode="json")}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reset", action="store_true",
                        help="Explicitly clear and reseed ONLY the marked demo database/uploads.")
    args = parser.parse_args(argv)
    try:
        result = seed_demo(reset=args.reset)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Demo seeding stopped: {exc}\n")
    print(f"Seeded {result['item_count']} synthetic items and one demo profile.")
    print(f"Database: {result['database']}\nUploads: {result['uploads']}")
    print("Development database/settings were not used. See docs/evaluation.md to launch the demo.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
