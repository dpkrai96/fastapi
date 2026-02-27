# HRMS Lite — Human Resource Management System

A lightweight, production-ready HR management system for tracking employees and daily attendance.

---

## Live URLs

| Service    | URL                            |
|------------|--------------------------------|
| Frontend   | `https://your-frontend.vercel.app` |
| Backend API| `https://your-api.railway.app`     |
| API Docs   | `https://your-api.railway.app/docs`|

> **Replace these** with your deployed URLs after following the deployment guide below.

---

## Project Overview

HRMS Lite provides an admin interface to:
- **Manage employees** — add, view, search, and delete employee records
- **Track attendance** — mark daily Present/Absent status and filter records
- **Dashboard** — live overview of headcount, today's attendance, and top performers

---

## Tech Stack

| Layer      | Technology                            |
|------------|---------------------------------------|
| Frontend   | React 18, Vite, custom CSS (no UI lib)|
| Backend    | FastAPI (Python 3.11)                 |
| Database   | SQLite (dev) / PostgreSQL (prod)      |
| Deployment | Vercel (frontend) + Railway (backend) |

---

## Project Structure

```
hrms-lite/
├── frontend/               # React + Vite app
│   ├── src/
│   │   ├── App.jsx         # Main application (single-file architecture)
│   │   └── main.jsx        # Entry point
│   ├── index.html
│   ├── vite.config.js
│   └── package.json
│
├── backend/                # FastAPI application
│   ├── main.py             # All routes, models, schemas, seeding
│   ├── requirements.txt
│   ├── Procfile            # For Railway / Heroku deployment
│   └── .env.example
│
└── README.md
```

---

## Running Locally

### Prerequisites
- Node.js 18+
- Python 3.11+

### Backend

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run the server (SQLite used by default)
uvicorn main:app --reload --port 8000
```

API will be available at `http://localhost:8000`  
Interactive docs: `http://localhost:8000/docs`

### Frontend

```bash
cd frontend

# Install dependencies
npm install

# Set backend URL (create .env file)
echo "VITE_API_BASE=http://localhost:8000" > .env

# Start dev server
npm run dev
```

Frontend will be available at `http://localhost:5173`

---

## API Reference

### Employees

| Method | Endpoint                    | Description         |
|--------|-----------------------------|---------------------|
| GET    | `/api/employees`            | List all employees  |
| POST   | `/api/employees`            | Add new employee    |
| GET    | `/api/employees/{id}`       | Get single employee |
| DELETE | `/api/employees/{id}`       | Delete employee     |

**POST /api/employees — Request Body:**
```json
{
  "id": "EMP005",
  "name": "Jane Smith",
  "email": "jane@company.com",
  "department": "Engineering"
}
```

### Attendance

| Method | Endpoint                              | Description               |
|--------|---------------------------------------|---------------------------|
| GET    | `/api/attendance`                     | List all records          |
| GET    | `/api/attendance?employee_id=EMP001`  | Filter by employee        |
| GET    | `/api/attendance?date_filter=2025-02-27` | Filter by date         |
| POST   | `/api/attendance`                     | Mark attendance           |

**POST /api/attendance — Request Body:**
```json
{
  "employee_id": "EMP001",
  "date": "2025-02-27",
  "status": "Present"
}
```

### Dashboard

| Method | Endpoint         | Description              |
|--------|------------------|--------------------------|
| GET    | `/api/dashboard` | Summary stats for today  |

---

## Deployment Guide

### Backend → Railway

1. Push code to GitHub
2. Go to [railway.app](https://railway.app) → New Project → Deploy from GitHub
3. Select the `backend/` folder (or set root directory)
4. Add environment variable: `DATABASE_URL=postgresql://...` (Railway provides this automatically if you add a PostgreSQL plugin)
5. Railway auto-detects the `Procfile` and deploys

### Frontend → Vercel

1. Go to [vercel.com](https://vercel.com) → New Project → Import from GitHub
2. Set **Framework Preset** to `Vite`
3. Set **Root Directory** to `frontend/`
4. Add environment variable: `VITE_API_BASE=https://your-api.railway.app`
5. Deploy

---

## Validation Rules

The backend enforces:
- Employee ID: required, ≤ 20 characters, must be unique
- Full Name: required, ≥ 2 characters
- Email: required, valid format, must be unique
- Department: required
- Attendance: employee must exist; no duplicate entries per employee per date

All validation errors return HTTP 422 (validation) or HTTP 409 (conflict) with descriptive messages.

---

## Assumptions & Limitations

- **Single admin user** — no authentication or role management implemented (out of scope per requirements)
- **No leave/payroll** — intentionally excluded per specification
- **SQLite in development** — automatically replaced by PostgreSQL via `DATABASE_URL` env var in production
- **Date timezone** — dates are stored and displayed in ISO format; timezone handling relies on client locale
- **Attendance deletion** — not implemented (employees can be deleted, which soft-removes their context)

---

## Bonus Features Implemented

- ✅ Filter attendance records by employee and/or date
- ✅ Display total present days per employee (with visual progress bar)
- ✅ Dashboard summary with attendance rate, stat cards, and top performers
