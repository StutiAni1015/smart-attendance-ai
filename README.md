# SmartAttend AI — Face Recognition Attendance System

<div align="center">

![SmartAttend Banner](https://img.shields.io/badge/SmartAttend-AI%20Attendance-6366f1?style=for-the-badge&logo=brain&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.0-black?style=flat-square&logo=flask)
![OpenCV](https://img.shields.io/badge/OpenCV-4.9-5C3EE8?style=flat-square&logo=opencv)
![MySQL](https://img.shields.io/badge/MySQL-8.0-4479A1?style=flat-square&logo=mysql&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green?style=flat-square)

**A production-grade AI attendance platform that detects and recognises student faces in real time through a webcam, marks attendance automatically, prevents spoofing, and provides rich analytics — built as a Final Year MCA Major Project.**

</div>

---

## Table of Contents

- [Project Overview](#-project-overview)
- [Features](#-features)
- [Architecture](#-architecture)
- [Tech Stack](#-tech-stack)
- [Database Schema](#-database-schema)
- [Installation](#-installation)
- [Project Structure](#-project-structure)
- [API Reference](#-api-reference)
- [Screenshots](#-screenshots)
- [Challenges & Solutions](#-challenges--solutions)
- [Future Improvements](#-future-improvements)
- [Learning Outcomes](#-learning-outcomes)

---

## 🎯 Project Overview

SmartAttend AI is a **full-stack AI-powered attendance management platform** built with Flask and the `face_recognition` library (dlib under the hood). It eliminates manual roll-calls by using a live webcam to identify students through their facial embeddings and marking attendance automatically — all within a polished, responsive dark-mode dashboard.

The system is designed to handle a real college environment: multiple departments, multiple subjects per session, duplicate-attendance prevention, export reports, email notifications, and anti-spoofing via blink-based liveness detection.

---

## ✨ Features

### Core
| Feature | Description |
|---------|-------------|
| **Admin Authentication** | Secure login with PBKDF2-SHA256 password hashing and session management |
| **Student CRUD** | Add, edit, soft-delete students with photo upload and academic metadata |
| **Face Registration** | Capture 5–20 webcam frames per student; average the face embeddings for robustness |
| **Real-time Recognition** | Sends frames to Flask at 2 FPS; recognised faces get bounding-box overlays in the browser |
| **Auto Attendance** | Marks present/late based on time-of-day; prevents duplicates per student/subject/day |
| **Attendance Log** | Browse, filter by date/subject, inline edit status |
| **Reports & CSV Export** | Student-wise summary with percentage; date-range CSV download |
| **Analytics Dashboard** | Monthly bar charts, department performance, weekly trend, today's donut chart |

### Advanced
| Feature | Description |
|---------|-------------|
| **Anti-Spoofing** | Eye Aspect Ratio (EAR) blink detection requires 2 blinks before recognising |
| **Confidence Display** | Face distance converted to a human-readable 50–100% confidence score |
| **Dark/Light Mode** | Persisted in `localStorage`; toggle from the top bar |
| **Email Notifications** | Configurable SMTP; absent-student bulk notifications; individual reports |
| **Modular Blueprint Architecture** | Clean separation of concerns via Flask Blueprints |
| **Responsive UI** | Works on tablets and desktops; mobile sidebar with hamburger toggle |

---

## 🏗 Architecture

```
Browser  ──WebRTC──►  JavaScript (camera.js)
                           │  base64 JPEG @ 2 FPS
                           ▼
                    Flask Blueprint (/attendance/api/recognize)
                           │
               ┌───────────┼───────────────────┐
               ▼           ▼                   ▼
        LivenessDetector  face_recognition   MySQL
        (EAR / dlib)      encode + compare   attendance table
               │           │
               └───────────┴──► JSON response (matches, confidence, location)
                                       │
                               JavaScript renders
                               bounding boxes on <canvas>
                               + adds card to feed
                               + shows toast notification
```

**Data flow for registration:**
1. Browser captures N frames (webcam `getUserMedia`)
2. Sends array of base64 strings to `/students/api/register-face/<id>`
3. Flask decodes images → `face_recognition.face_encodings()`
4. Averages N encodings → serialises with `pickle` → stores in `face_encodings.encoding_data` (LONGBLOB)

---

## 🛠 Tech Stack

| Layer | Technology |
|-------|-----------|
| **Backend**   | Python 3.10+, Flask 3, Blueprints, Flask-Mail |
| **CV / ML**   | face_recognition (dlib), OpenCV, NumPy, imutils |
| **Database**  | MySQL 8, PyMySQL |
| **Frontend**  | Vanilla JS, HTML5, CSS custom properties (no framework required) |
| **Charts**    | Chart.js 4 |
| **Icons**     | Font Awesome 6 |
| **Security**  | Werkzeug password hashing, session secrets, EAR liveness detection |

---

## 🗄 Database Schema

```sql
departments      ── 1:N ──► students
students         ── 1:1 ──► face_encodings
students         ── 1:N ──► attendance
subjects         ── 1:N ──► attendance
admins           ── 1:N ──► attendance       (manual marks)
admins           ── 1:N ──► attendance_sessions
```

Key constraints:
- `UNIQUE (student_id, subject_id, date)` on `attendance` prevents duplicate daily entries
- `ON DELETE CASCADE` from students → face_encodings and attendance
- Soft-delete via `is_active = FALSE` on students

---

## 📦 Installation

### Prerequisites
- Python 3.10+
- MySQL 8.0+
- CMake (required by dlib)
- `libboost-python-dev` (Linux) or Xcode CLI tools (macOS)

### macOS
```bash
brew install cmake boost boost-python3 mysql
```

### Ubuntu / Debian
```bash
sudo apt-get install cmake libboost-all-dev libmysqlclient-dev python3-dev
```

### Step 1 – Clone & virtual environment
```bash
git clone https://github.com/yourusername/smart-attendance-ai
cd smart-attendance-ai
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
```

### Step 2 – Install dependencies
```bash
pip install -r requirements.txt
```
> **Note:** `dlib` compiles from source and may take 5–10 minutes.

### Step 3 – Environment variables
```bash
cp .env.example .env
# Edit .env with your MySQL credentials and secret key
```

### Step 4 – Initialise the database
```bash
python init_db.py
```
This creates the database, applies the schema, seeds departments, subjects, admin account, sample students, and 30 days of synthetic attendance data.

### Step 5 – (Optional) Liveness detection model
Download `shape_predictor_68_face_landmarks.dat` from [dlib's model zoo](http://dlib.net/files/shape_predictor_68_face_landmarks.dat.bz2) and place it in `models/`.

### Step 6 – Run
```bash
python app.py
```
Open [http://localhost:5000](http://localhost:5000)

**Default credentials:** `admin@attendance.edu` / `Admin@123`

---

## 📁 Project Structure

```
smart_attendance_system/
│
├── app.py                          # Flask application factory
├── config.py                       # Environment-based configuration
├── init_db.py                      # One-time DB setup & seeder
├── requirements.txt
├── .env.example
│
├── database/
│   └── schema.sql                  # Full DDL with indexes and seeds
│
├── models/                         # (DB interaction via utils/db.py)
│
├── routes/
│   ├── auth.py                     # Login / logout / profile blueprint
│   ├── dashboard.py                # Dashboard + stats API
│   ├── students.py                 # Student CRUD + face registration API
│   ├── attendance.py               # Mark attendance + recognition API
│   └── reports.py                  # Reports, analytics, CSV export
│
├── utils/
│   ├── db.py                       # Connection pool, query helpers
│   ├── helpers.py                  # Decorators, image utils, pagination
│   └── email_utils.py              # Flask-Mail wrappers
│
├── face_recognition_module/
│   ├── face_detector.py            # Haarcascade + DNN detectors
│   ├── face_encoder.py             # Encoding extraction, serialisation
│   ├── face_recognizer.py          # Matching, confidence scoring
│   └── liveness_detector.py        # EAR blink-based anti-spoofing
│
├── static/
│   ├── css/main.css                # Full design system (glassmorphism dark)
│   ├── js/main.js                  # Toast, sidebar, theme, table sort
│   ├── js/camera.js                # WebRTC, recognition loop, canvas overlay
│   └── uploads/faces/              # Student photo uploads
│
└── templates/
    ├── base.html                   # Sidebar + topbar shell
    ├── login.html
    ├── dashboard.html
    ├── profile.html
    ├── error.html
    ├── students/
    │   ├── index.html              # Card grid with search/filter
    │   ├── add.html
    │   ├── edit.html
    │   ├── view.html               # Student profile + attendance history
    │   └── register_face.html      # Webcam capture for encoding
    ├── attendance/
    │   ├── mark.html               # Live recognition interface
    │   └── index.html              # Attendance log + inline edit
    ├── reports/
    │   └── index.html              # Summary table + daily trend chart
    └── analytics/
        └── index.html              # Monthly + department charts
```

---

## 🔌 API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/attendance/api/recognize` | Recognise faces in a base64 frame |
| POST | `/attendance/api/start-session` | Start an attendance session |
| POST | `/attendance/api/stop-session` | End the current session |
| POST | `/attendance/api/mark-manual` | Manually mark/update attendance |
| GET  | `/attendance/api/today-summary` | JSON list of all students with today's status |
| POST | `/students/api/register-face/<id>` | Register face encodings for a student |
| GET  | `/reports/api/summary` | Student-wise attendance summary (JSON) |
| GET  | `/reports/api/daily-trend` | Daily present/absent counts for N days |
| GET  | `/reports/export/csv` | Download attendance as CSV |
| GET  | `/api/weekly-trend` | 7-day attendance for dashboard chart |

---

## 📸 Screenshots

> Run the project and visit these pages:

- **Login** — `http://localhost:5000/login`
- **Dashboard** — `http://localhost:5000/`
- **Mark Attendance** — `http://localhost:5000/attendance/mark`
- **Students** — `http://localhost:5000/students/`
- **Register Face** — `http://localhost:5000/students/<id>/register-face`
- **Reports** — `http://localhost:5000/reports/`
- **Analytics** — `http://localhost:5000/reports/analytics`

---

## 🧩 Challenges & Solutions

| Challenge | Solution |
|-----------|----------|
| Slow `dlib` compilation on CI | Document steps clearly; provide fallback Haarcascade path |
| Photo spoofing attacks | EAR-based blink detection using 68-point facial landmarks |
| Duplicate attendance on refresh | `UNIQUE (student_id, subject_id, date)` DB constraint + server-side check |
| Webcam CORS in development | Flask serves everything from the same origin; no CORS needed |
| Face detection under poor lighting | Histogram equalization pre-processing before Haarcascade |
| Multiple faces in frame | Loop over all detected faces; mark each independently |
| Encoding serialisation in MySQL | `pickle.dumps()` to LONGBLOB; version field for future migrations |

---

## 🚀 Future Improvements

- [ ] WebSocket-based real-time push (replace polling loop)
- [ ] Multi-camera support for large halls
- [ ] Mobile-native app (Flutter) using the existing REST API
- [ ] Federated learning for cross-institution model updates
- [ ] Deepfake/video-replay detection using optical flow
- [ ] LDAP / SSO integration for enterprise deployments
- [ ] Cloud deployment guide (AWS EC2 + RDS)
- [ ] PDF report generation with ReportLab

---

## 📚 Learning Outcomes

1. **Computer Vision** — Face detection (Haarcascade, DNN), facial landmark prediction, embedding comparison
2. **Anti-Spoofing** — Liveness detection via Eye Aspect Ratio (EAR) using dlib's 68-point model
3. **Flask Architecture** — Blueprints, application factory pattern, context processors, teardown hooks
4. **Database Design** — Normalised relational schema, composite unique constraints, soft deletes
5. **Async Browser APIs** — `getUserMedia`, `requestAnimationFrame`, `fetch`, Canvas 2D API
6. **UX Engineering** — CSS custom properties, glassmorphism, dark/light mode, toast system
7. **Security** — PBKDF2 hashing, session management, input validation, file-type checks

---

## 👨‍💻 Author

Built as a Final Year MCA Major Project.

---

## 📄 License

MIT License — free to use for academic and personal projects.
