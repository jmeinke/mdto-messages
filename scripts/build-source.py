"""Archive the tracked release commit. Usage: python scripts/build-source.py OUTPUT.zip"""
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
dest = Path(sys.argv[1]).resolve()
if dest.is_relative_to(root):
    raise ValueError("Choose a destination outside the source checkout.")
subprocess.run(
    ["git", "archive", "--format=zip", "--prefix=mdto-messages/",
     "--output", str(dest), "HEAD"], cwd=root, check=True
)
