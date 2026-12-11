"""Build a source + compiled frontend release without credentials or user data."""
from pathlib import Path
import hashlib
import re
import tarfile

root = Path(__file__).resolve().parents[2]
output = root.parent / "output" / "release"
output.mkdir(parents=True, exist_ok=True)
target = output / "party-building-20261021.tar.gz"
files = list((root / "backend/backend/app").rglob("*.py"))
files += [root / "backend/backend/requirements.txt"]
files += list((root / "deploy/release").glob("*"))
for folder in ("frontend/dist", "admin-frontend/dist"):
    files += [p for p in (root / folder).rglob("*") if p.is_file() and p.suffix != ".map" and not p.name.startswith("server.")]
for path in files:
    if not path.is_file():
        continue
    data = path.read_bytes()
    if re.search(rb"(?:sk-[a-zA-Z0-9]{20,}|tvly-[a-zA-Z0-9-]{20,})", data):
        raise RuntimeError(f"Credential-like string in release: {path.relative_to(root)}")
with tarfile.open(target, "w:gz") as archive:
    for path in sorted(set(files)):
        if path.is_file():
            archive.add(path, arcname=path.relative_to(root).as_posix())
with tarfile.open(target) as archive:
    names = archive.getnames()
    assert not any("/data/" in p or "/uploads/" in p or p.endswith(".env") for p in names)
print(f"Release: {target}")
print(f"Files: {len(names)}; bytes: {target.stat().st_size}")
print(f"SHA256: {hashlib.sha256(target.read_bytes()).hexdigest()}")
