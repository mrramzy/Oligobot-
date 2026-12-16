"""Create a private, verified local snapshot before changing the project."""
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def main():
    os.umask(0o077)
    base = ROOT.parent / "backups"
    base.mkdir(mode=0o700, exist_ok=True)
    if base.is_symlink() or ROOT in base.resolve().parents:
        raise RuntimeError("Backup destination must be outside the repository")
    revision = git("rev-parse", "HEAD")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    directory = Path(tempfile.mkdtemp(prefix=f"{stamp}-{revision[:10]}-", dir=base))
    bundle = directory / "source.bundle"
    git("bundle", "create", str(bundle), "--all", "HEAD")
    git("bundle", "verify", str(bundle))
    archive = directory / "workspace.tar.gz"
    skip = {".git", "__pycache__", ".venv", ".pytest_cache", "node_modules"}
    with tarfile.open(archive, "w:gz", dereference=False) as out:
        out.add(ROOT, arcname="project", filter=lambda m:
                None if Path(m.name).name in skip else m)
    with tarfile.open(archive) as src:
        if not src.getmembers():
            raise RuntimeError("Empty archive")
    with (directory / "SHA256SUMS").open("x") as manifest:
        for path in (bundle, archive):
            with path.open("rb") as stream:
                print(hashlib.file_digest(stream, "sha256").hexdigest(), path.name,
                      sep="  ", file=manifest)
    print(directory)


if __name__ == "__main__":
    main()
