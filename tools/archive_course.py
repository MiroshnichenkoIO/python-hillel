"""Архів курсу для переносу на інший комп'ютер.

Пакує всю папку курсу разом з .git (історія і всі гілки), але без
віртуальних оточень, node_modules, кешів і файлів з паролями (.env тощо).
Оточення вдома відновлює restore_course.ps1 зі знімків tools/venvs.

Запуск:  python tools/archive_course.py <куди.zip> [додаткова_папка]
"""

import fnmatch
import os
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "staticfiles",
    ".playwright-mcp",
    "htmlcov",
}
SECRET_FILES = [
    ".env",
    ".env.*",
    "*.dpapi",
    "http-client.private.env.json",
    "secrets.env",
]
SKIP_FILES = ["*.pyc", "*.pyo", ".coverage", "*.log"]


def is_secret(name: str) -> bool:
    """Файл, у якому можуть бути паролі (крім .env.example)."""
    if name.endswith(".example"):
        return False
    return any(fnmatch.fnmatch(name, mask) for mask in SECRET_FILES)


def tracked(root: Path) -> set[str]:
    """Файли, які вже є в git: їх беремо в архів завжди."""
    result = subprocess.run(
        ["git", "-C", str(root), "-c", "core.quotepath=off", "ls-files", "-z"],
        capture_output=True,
    )
    return set(result.stdout.decode("utf-8").split("\0")) - {""}


def walk(root: Path):
    """Файли курсу для архіву і список пропущених секретів."""
    in_git = tracked(root)
    secrets: list[str] = []
    files: list[Path] = []
    for folder, dirs, names in os.walk(root):
        path = Path(folder)
        dirs[:] = [
            d
            for d in dirs
            if d not in SKIP_DIRS and not (path / d / "pyvenv.cfg").exists()
        ]
        for name in names:
            full = path / name
            rel = full.relative_to(root).as_posix()
            if rel in in_git:
                files.append(full)
            elif is_secret(name):
                secrets.append(rel)
            elif not any(fnmatch.fnmatch(name, m) for m in SKIP_FILES):
                files.append(full)
    return files, secrets


def main() -> None:
    target = Path(sys.argv[1]).resolve()
    if target.suffix.lower() != ".zip" or target.is_dir():
        sys.exit(f"Архів має бути файлом .zip, а не {target}")
    extra = Path(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2] else None
    files, secrets = walk(ROOT)
    size = 0
    with zipfile.ZipFile(
        target, "w", zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True
    ) as archive:
        for full in files:
            if full == target:
                continue
            arcname = "PY/" + full.relative_to(ROOT).as_posix()
            try:
                archive.write(full, arcname)
                size += full.stat().st_size
            except OSError as error:
                print(f"  ! пропущено {arcname}: {error}")
        if extra and extra.is_dir():
            for full in extra.rglob("*"):
                if full.is_file():
                    arcname = "extra/" + full.relative_to(extra).as_posix()
                    archive.write(full, arcname)
            print(f"Додаткова папка: {extra} -> extra/")
        archive.writestr(
            "PY/tools/SKIPPED_SECRETS.txt",
            "Не увійшли в архів (можуть містити паролі):\n"
            + "\n".join(secrets)
            + "\n",
        )
    print(f"Файлів: {len(files)}, {size / 1048576:.0f} МБ до стиснення")
    print(f"Архів: {target} ({target.stat().st_size / 1048576:.0f} МБ)")
    print(f"Секретних файлів пропущено: {len(secrets)}")
    for name in secrets:
        print(f"  - {name}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
