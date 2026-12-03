# QuickAttend — Smart Face Recognition Attendance Management System

QuickAttend is a full-stack, production-ready AI face recognition attendance management system built with **React + Vite + TypeScript + Tailwind CSS**, **Python FastAPI + WebSocket**, **SQLAlchemy + Alembic**, **PostgreSQL** (with automatic SQLite fallback for standalone local execution), and **OpenCV + dlib 128-D ResNet** face recognition with **multi-signal anti-spoofing liveness detection**.

---

## Key Features

- **Role-Based Access Control (RBAC)**:
  - **ADMIN**: Full platform administration, student/teacher/class/subject CRUD, face enrollment & deletion, system biometric thresholds, database backups, and institutional reports.
  - **TEACHER**: View assigned classes, start/end live attendance sessions, run real-time webcam face recognition, perform audited manual fallback corrections, and export reports.
  - **STUDENT**: View personal profile, biometric consent status, enrolled classes, overall & subject-wise attendance percentage, and attendance history.
- **Biometric Security, File Firewall & Code-Error Protection**:
  - **File & Payload Firewall** (`backend/app/core/firewall.py`): validates image magic bytes (JPEG/PNG/WEBP/BMP), blocks disguised HTML/SVG/script/executable payloads, enforces size & pixel bounds, prevents path traversal (`../`), and attaches hardened HTTP security headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`).
  - **Global Error Guards**: FastAPI global exception handlers + React `ErrorBoundary` catch unexpected runtime/file errors gracefully.
  - **App Icon & Installable Web App**: Includes `favicon.svg`, `icon-192.png`, `icon-512.png`, `apple-touch-icon.png`, and `manifest.webmanifest`.
  - Informed biometric consent required prior to face enrollment.
  - 128-D ResNet face embeddings encrypted at rest using Fernet (`cryptography`) + SHA-256 integrity hash.
  - Raw captured frames are discarded by default unless explicitly enabled via `STORE_RAW_FACE_IMAGES=true`.
  - Configurable retention policy (`BIOMETRIC_RETENTION_DAYS`) and one-click biometric data deletion (`DELETE /api/face/{student_id}`).
  - Non-biometric teacher verification fallback supported.
- **Anti-Spoofing Liveness Detection**:
  - Multi-frame temporal micro-motion / Eye Aspect Ratio (EAR) blink & pose shift analysis (rejects static photo / replay spoofs).
  - Laplacian sharpness & 2D FFT high-frequency Moiré texture analysis.
  - YCrCb & HSV skin chrominance diversity check.
- **Duplicate & Unknown Protection**:
  - Enforces `(student_id, session_id)` unique constraint at both application and database layers.
  - Rejects unknown or low-confidence faces below configurable threshold (`face_similarity_threshold`).
  - Verifies student enrollment in the target class before marking attendance.
- **Reporting & Exports**:
  - Daily, Weekly, Monthly, Student-wise, Class-wise, Subject-wise, and Defaulter List (<75%) reports.
  - Export real filtered data to **Excel (.xlsx)**, **CSV**, and **PDF**.

---

## Project Structure

```text
faceattend-ai/
├── frontend/               # React + Vite + TypeScript + Tailwind + Recharts
├── backend/                # FastAPI REST + WebSocket API, SQLAlchemy, Alembic
│   ├── app/
│   │   ├── api/            # auth, students, academics, face, attendance, admin
│   │   ├── core/           # config, JWT/bcrypt/Fernet security, RBAC deps, rate limiter
│   │   ├── db/             # session & idempotent seed
│   │   ├── ml/             # OpenCV + dlib face detection, 128-D embeddings & liveness
│   │   ├── models/         # 14 relational SQLAlchemy models
│   │   ├── schemas/        # Pydantic validation schemas
│   │   └── services/       # audit logs, settings, WebSocket manager, XLSX/CSV/PDF exports
│   ├── alembic/            # Database migrations
│   └── tests/              # End-to-end integration tests with real face images
├── database/               # PostgreSQL init script & local SQLite file (when used)
├── ml_models/              # Optional local dlib model directory
├── uploads/                # Profile pictures & database backups
├── docker-compose.yml      # Full PostgreSQL + FastAPI + Nginx Frontend stack
├── .env.example            # Environment variable template
└── README.md
```

---

## Installation & Environment Setup

### Option 1: One-Click Automated Installer (Recommended for Local Desktop / Server)

**Windows:**
1. Double-click `install.bat` (or run `.\install.ps1` in PowerShell).
   - Verifies Python 3.12+ and Node.js 20+
   - Generates `.env` with unique cryptographic keys (`SECRET_KEY`, `JWT_SECRET_KEY`, and Fernet `BIOMETRIC_ENCRYPTION_KEY`)
   - Creates `backend/.venv`, installs dependencies, and applies Alembic migrations
   - Installs frontend packages, builds the production bundle + PWA app icons, and runs `scripts/verify_system.py`
2. Launch the app anytime by double-clicking `start_app.bat` (or running `.\start_app.ps1`).
3. *(Optional for LAN access)* Run `scripts\setup_windows_firewall.ps1` in an Administrator PowerShell window to allow Private-network inbound traffic on ports `8000` and `5173`.

**Linux / macOS:**
```bash
chmod +x install.sh start_app.sh
./install.sh
./start_app.sh
```

### Option 3: Host on Streamlit / Streamlit Community Cloud

QuickAttend includes a complete Python Streamlit entrypoint ([`streamlit_app.py`](streamlit_app.py)), root [`requirements.txt`](requirements.txt), [`packages.txt`](packages.txt), [`runtime.txt`](runtime.txt), and [`.streamlit/config.toml`](.streamlit/config.toml).

**Run locally with Streamlit:**
```bash
cd faceattend-ai
.\backend\.venv\Scripts\streamlit.exe run streamlit_app.py --server.port 8501
```
Or double-click `start_streamlit.bat`.

**Deploy on Streamlit Community Cloud (`share.streamlit.io`):**
1. Push the `faceattend-ai` repository to GitHub (make sure `.env` stays ignored via `.gitignore`).
2. Go to [https://share.streamlit.io](https://share.streamlit.io) → **Create app** → **Yup, I have an app**.
3. Select your GitHub repository and branch, and set **Main file path** to `streamlit_app.py` (or `faceattend-ai/streamlit_app.py` if `faceattend-ai` is a subfolder).
4. Under **Advanced settings → Secrets**, optionally paste your PostgreSQL `DATABASE_URL` and keys:
   ```toml
   DATABASE_URL = "postgresql+psycopg2://..."
   SECRET_KEY = "your-long-random-secret"
   JWT_SECRET_KEY = "your-long-random-jwt-secret"
   BIOMETRIC_ENCRYPTION_KEY = "your-fernet-key"
   ```
5. Click **Deploy**.

### Option 4: Docker Compose (PostgreSQL Production Stack)

1. Copy `.env.example` to `.env` and update secrets (`SECRET_KEY`, `JWT_SECRET_KEY`, `BIOMETRIC_ENCRYPTION_KEY`):
   ```bash
   cp .env.example .env
   ```
2. Generate a Fernet biometric encryption key:
   ```bash
   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```
3. Start PostgreSQL, Backend, and Frontend:
   ```bash
   docker compose up --build -d
   ```
4. Open the application:
   - Frontend: `http://localhost:5173`
   - Backend API Docs (Swagger): `http://localhost:8000/docs`

### Option 2: Local Development Setup (Windows / macOS / Linux)

#### 1. Backend Setup
```bash
cd faceattend-ai/backend
python -m venv --system-site-packages .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
# source .venv/bin/activate

pip install -r requirements.txt
```

#### 2. Database Setup & Migrations
- **PostgreSQL**: Set `DATABASE_URL=postgresql+psycopg2://faceattend:faceattend_pass@localhost:5432/faceattend_db` in `faceattend-ai/.env`.
- **Standalone Local SQLite** (default if `DATABASE_URL` is omitted): Automatically uses `faceattend-ai/database/faceattend.db`.

Run Alembic migrations:
```bash
cd faceattend-ai/backend
alembic upgrade head
```

Start the FastAPI backend:
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
On startup, the backend automatically initializes starter roles (`ADMIN`, `TEACHER`, `STUDENT`), default biometric settings, departments, courses, and starter accounts:
- **Admin**: `admin@faceattend.ai` / `Admin@123`
- **Teacher**: `teacher@faceattend.ai` / `Teacher@123`
- **Student**: `student@faceattend.ai` / `Student@123`

#### 3. Frontend Setup
```bash
cd faceattend-ai/frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.

---

## Usage Workflows

### How to Register Students
1. Log in as **Admin** (`admin@faceattend.ai`).
2. Navigate to **Students** in the sidebar and click **Register Student**.
3. Fill in Full Name, Roll Number, Email, Phone, Department, Course, Semester, Section, optional Profile Picture, and select Class enrollments.
4. Click **Create Student**.

### How to Register Student Faces
1. Navigate to **Face Registration** (or click **Enroll Face** next to any student).
2. Select the student and confirm **Informed Biometric Consent**.
3. Click **Open Webcam** (or upload images as fallback) and capture **Front**, **Left**, and **Right** face angles.
4. The system verifies **exactly one face** is visible and checks sharpness, lighting, and face size.
5. Click **Save Face Registration** to store the Fernet-encrypted 128-D embeddings.

### How to Start Live Attendance
1. Log in as **Teacher** (`teacher@faceattend.ai`) or **Admin**.
2. Go to **Live Attendance** in the sidebar.
3. Select **Class**, **Subject**, **Date**, and optional **Session Label**.
4. Click **START ATTENDANCE** and grant browser webcam permission.
5. Students look at the camera naturally; the system draws bounding boxes, verifies **anti-spoofing liveness**, matches embeddings against enrolled class students, prevents duplicate marking, and broadcasts live updates.
6. Use the **Teacher Verification Fallback** panel for non-biometric or manual check-ins, and click **End Session** when finished (unmarked students can be auto-marked `Absent`).

### How to Generate & Export Reports
1. Navigate to **Reports**.
2. Filter by Date Range, Department, Class, Subject, Student, Semester, or Status and click **Generate Report**.
3. Switch between **Student-wise**, **Class-wise**, **Subject-wise**, **Daily**, **Weekly**, **Monthly**, and **Defaulter List** views.
4. Click **Export Excel (.xlsx)**, **Export CSV**, or **Export PDF**.

---

## Running Tests

Run the backend end-to-end integration test suite (including real OpenCV + dlib face detection, enrollment, matching, unknown rejection, liveness anti-spoofing, duplicate prevention, RBAC, and XLSX/CSV/PDF exports):

```bash
cd faceattend-ai/backend
pytest -v
```

Build the frontend production bundle:
```bash
cd faceattend-ai/frontend
npm run build
```
