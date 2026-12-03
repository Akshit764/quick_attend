#!/usr/bin/env bash
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

echo "=== QuickAttend — Automated Installer ==="
command -v python3 >/dev/null 2>&1 || { echo "Python 3.12+ required"; exit 1; }
command -v node >/dev/null 2>&1 || { echo "Node.js 20+ required"; exit 1; }

if [ ! -f .env ]; then
  cp .env.example .env
  python3 - <<'PY'
import secrets
from pathlib import Path
from cryptography.fernet import Fernet
env = Path(".env")
text = env.read_text()
text = text.replace("SECRET_KEY=change-me-to-a-long-random-hex-secret-in-production-64-chars", f"SECRET_KEY={secrets.token_hex(32)}")
text = text.replace("JWT_SECRET_KEY=change-me-jwt-secret-key-min-32-characters-long", f"JWT_SECRET_KEY={secrets.token_hex(32)}")
text = text.replace("BIOMETRIC_ENCRYPTION_KEY=", f"BIOMETRIC_ENCRYPTION_KEY={Fernet.generate_key().decode()}")
text = text.replace("DATABASE_URL=postgresql+psycopg2://faceattend:faceattend_pass@localhost:5432/faceattend_db", f"DATABASE_URL=sqlite:///{Path.cwd().as_posix()}/database/faceattend.db")
env.write_text(text)
PY
fi

cd backend
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
cd ../frontend
npm install
npm run build
cd ..
./backend/.venv/bin/python scripts/verify_system.py
echo "Installation complete! Run ./start_app.sh to start QuickAttend."
