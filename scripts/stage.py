"""Copy approved application files into a fresh version directory."""
from pathlib import Path
import shutil
import sys

root, stage = map(Path, sys.argv[1:3])
server = sys.argv[3] == "yes"
skip = {"__pycache__", ".venv", "venv", "node_modules", "media", "uploads",
        "exports", "backups", "tests", "fixtures", "logs", "private", "data"}
secret = {".env", "secrets.py", "settings_local.py", "local_settings.py", "local.py"}

def copy_tree(src, dst, allowed):
    if src.is_symlink() or not src.is_dir() or not src.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Invalid input directory {src}")
    dst.mkdir(parents=True, exist_ok=True)
    for item in sorted(src.iterdir()):
        key = item.name.lower()
        if item.is_symlink() or getattr(item.lstat(), "st_file_attributes", 0) & 1024:
            raise ValueError(f"Link or reparse point in release input: {item}")
        if key in skip or key.startswith(".") or key in secret:
            continue
        target = dst / item.name
        if item.is_dir():
            copy_tree(item, target, allowed)
        elif item.suffix.lower() in allowed:
            shutil.copyfile(item, target)

backend = root / "backend"
for name in ("config", "apps"):
    copy_tree(backend / name, stage / name, {".py",".html",".css",".js",".json",".mo",".po"})
for name in ["start.py", "manage.py"] + (["requirements-server.txt"] if server else []):
    shutil.copyfile(backend / name, stage / name)
copy_tree(root / "frontend" / "dist", stage / "web",
          {".html",".js",".mjs",".css",".png",".webp",".jpg",".ico",".svg",".woff",".woff2",".ttf",".json",".wasm"})
copy_tree(backend / "templates" / "builtin", stage / "templates" / "builtin", {".xlsx",".docx",".json"})
for required in ("config/wsgi.py", "apps/__init__.py", "web/index.html", "start.py"):
    if not (stage / required).is_file():
        raise ValueError(f"Missing packaged input: {required}")
