from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"

if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))


def main() -> int:
    errors: list[str] = []
    print("=== QuickAttend System & File Integrity Check ===")

    # 1. Check required directories
    for d in ["backend", "frontend", "database", "uploads", "uploads/profiles", "uploads/backups"]:
        p = ROOT / d
        p.mkdir(parents=True, exist_ok=True)
        print(f"[OK] Directory ready: {d}")

    # 2. Check .env
    env_file = ROOT / ".env"
    if not env_file.exists():
        print("[WARN] .env file not found (default dev config will be used). Run install script to generate secure .env.")
    else:
        print("[OK] .env configuration present")

    # 3. Check required dlib models
    spec = importlib.util.find_spec("face_recognition_models")
    if spec and spec.origin:
        mdir = Path(spec.origin).resolve().parent / "models"
    else:
        mdir = ROOT / "ml_models"

    for fname in ["shape_predictor_68_face_landmarks.dat", "dlib_face_recognition_resnet_model_v1.dat"]:
        if (mdir / fname).exists():
            print(f"[OK] ML Model found: {fname}")
        else:
            errors.append(f"Missing ML model file: {mdir / fname}")

    # 4. Check backend imports & firewall
    try:
        from app.main import app  # noqa: F401
        from app.core.firewall import validate_and_decode_image_base64  # noqa: F401
        print("[OK] FastAPI app & Security/File Firewall loaded cleanly")
    except Exception as exc:
        errors.append(f"Backend import failure: {exc}")

    # 5. Check frontend icons & build
    for icon in ["favicon.svg", "icon-192.png", "icon-512.png", "manifest.webmanifest"]:
        if (FRONTEND / "public" / icon).exists():
            print(f"[OK] App icon asset present: {icon}")
        else:
            errors.append(f"Missing frontend icon asset: {icon}")

    if errors:
        print("\nINTEGRITY CHECK FAILED:")
        for err in errors:
            print(f"  - {err}")
        return 1

    print("\nAll integrity, model, icon, and firewall checks PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
