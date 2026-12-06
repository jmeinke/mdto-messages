"""Write reproducible skill and plugin release archives."""

import hashlib
import zipfile
from collections.abc import Iterable
from pathlib import Path


def write_archive(path: Path, entries: Iterable[tuple[str, bytes]]) -> None:
    """Write entries in the supplied order with fixed metadata and stored bytes."""
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in entries:
            entry = zipfile.ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    path.with_suffix(".zip.sha256").write_text(f"{digest}  {path.name}\n", encoding="ascii")
