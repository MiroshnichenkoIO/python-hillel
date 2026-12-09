"""Знімок віртуальних оточень курсу.

Шукає всі venv (папки з pyvenv.cfg), для кожного зберігає `pip freeze`
у tools/venvs/ і список у tools/venvs/manifest.json. Вдома restore_course.ps1
створює оточення заново саме з цими версіями пакетів.

Запуск:  python tools/venv_snapshot.py
"""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tools" / "venvs"
SKIP_DIRS = {".git", "node_modules", "__pycache__", "site-packages"}


def find_venvs(root: Path) -> list[Path]:
    """Усі venv під root, без вкладених у інші venv."""
    found: list[Path] = []
    stack = [root]
    while stack:
        folder = stack.pop()
        if (folder / "pyvenv.cfg").is_file():
            found.append(folder)
            continue
        for child in folder.iterdir():
            if child.is_dir() and child.name not in SKIP_DIRS:
                stack.append(child)
    return sorted(found)


def python_version(venv: Path) -> str:
    """Версія Python з pyvenv.cfg, наприклад 3.12."""
    text = (venv / "pyvenv.cfg").read_text(encoding="utf-8")
    match = re.search(r"^version(?:_info)?\s*=\s*(\d+\.\d+)", text, re.M)
    return match.group(1) if match else ""


def freeze(venv: Path) -> list[str]:
    """Пакети оточення; локальні шляхи (file://, -e) пропускаємо."""
    python = venv / "Scripts" / "python.exe"
    if not python.exists():
        python = venv / "bin" / "python"
    result = subprocess.run(
        [str(python), "-m", "pip", "freeze"],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if result.returncode != 0:
        print(f"  ! pip freeze не спрацював: {result.stderr.strip()[:200]}")
        return []
    return [
        line
        for line in result.stdout.splitlines()
        if line and not line.startswith("-e") and "file://" not in line
    ]


def snapshot_name(rel: str) -> str:
    """Ім'я файлу знімка з відносного шляху venv."""
    return re.sub(r"[\\/ ]+", "__", rel).strip("_") + ".txt"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.txt"):
        old.unlink()
    manifest = []
    for venv in find_venvs(ROOT):
        rel = venv.relative_to(ROOT).as_posix()
        packages = freeze(venv)
        name = snapshot_name(rel)
        (OUT / name).write_text("\n".join(packages) + "\n", encoding="utf-8")
        manifest.append(
            {
                "venv": rel,
                "python": python_version(venv),
                "packages": name,
                "count": len(packages),
            }
        )
        print(f"{rel}: Python {manifest[-1]['python']}, {len(packages)} пак.")
    (OUT / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Знімків: {len(manifest)} -> {OUT}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
