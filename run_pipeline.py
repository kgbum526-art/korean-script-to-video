from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STEPS = ["src.step1_parse", "src.step2_audio", "src.step3_images", "src.step4_render"]


def main() -> None:
    for module in STEPS:
        print(f"\n=== {module.rsplit('.', 1)[-1]} ===", flush=True)
        subprocess.run([sys.executable, "-m", module], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
