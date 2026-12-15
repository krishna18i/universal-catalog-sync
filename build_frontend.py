import os
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parent
FRONTEND = ROOT / "frontend"
NPM = "npm.cmd" if os.name == "nt" else "npm"


def main() -> None:
    if os.getenv("VERCEL") == "1" or not (FRONTEND / "node_modules").exists():
        subprocess.run([NPM, "ci"], cwd=FRONTEND, check=True)
    subprocess.run([NPM, "run", "build"], cwd=FRONTEND, check=True)


if __name__ == "__main__":
    main()
