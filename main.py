"""
HRMS Lite - FastAPI Backend with MySQL
======================================
Tech: FastAPI + SQLAlchemy 2.x + PyMySQL + Pydantic v2
DB:   MySQL 8.x
"""

from fastapi import FastAPI, HTTPException, Depends, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import (
    create_engine, Column, String, Date, Integer,
    DateTime, Enum as SAEnum, UniqueConstraint, text
)
from sqlalchemy.orm import DeclarativeBase, sessionmaker, Session
from pydantic import BaseModel, field_validator, EmailStr
from datetime import date, datetime
from typing import Optional, List
import enum
import os
import re
from dotenv import load_dotenv

load_dotenv()

# ══════════════════════════════════════════════════════════════
#  DATABASE CONFIG
# ══════════════════════════════════════════════════════════════

MYSQL_USER     = os.getenv("MYSQL_USER",     "root")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "password")
MYSQL_HOST     = os.getenv("MYSQL_HOST",     "localhost")
MYSQL_PORT     = os.getenv("MYSQL_PORT",     "3306")
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "hrms_lite")

# PyMySQL dialect — pure Python, no C extensions needed
DATABASE_URL = (
    f"mysql+pymysql://{MYSQL_USER}:{MYSQL_PASSWORD}"
    f"@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DATABASE}"
    f"?charset=utf8mb4"
)

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,        # Reconnect if connection dropped
    pool_size=10,
    max_overflow=20,
    pool_recycle=3600,         # Recycle connections every hour
    echo=False,                # Set True to log SQL queries
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


# ══════════════════════════════════════════════════════════════
#  ORM MODELS
# ══════════════════════════════════════════════════════════════

class Base(DeclarativeBase):
    pass


class AttendanceStatus(str, enum.Enum):
    present = "Present"
    absent  = "Absent"


class Employee(Base):
    __tablename__ = "employees"

    id         = Column(String(20),  primary_key=True, index=True,     comment="Unique employee identifier, e.g. EMP001")
    name       = Column(String(100), nullable=False,                   comment="Full name")
    email      = Column(String(150), nullable=False, unique=True,      comment="Work email address")
    department = Column(String(100), nullable=False,                   comment="Department name")
    created_at = Column(DateTime,    nullable=False, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("email", name="uq_employees_email"),
    )


class Attendance(Base):
    __tablename__ = "attendance"

    id          = Column(Integer,          primary_key=True, autoincrement=True)
    employee_id = Column(String(20),       nullable=False, index=True,   comment="FK → employees.id")
    date        = Column(Date,             nullable=False,               comment="Attendance date")
    status      = Column(SAEnum(AttendanceStatus), nullable=False,       comment="Present or Absent")
    created_at  = Column(DateTime,         nullable=False, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("employee_id", "date", name="uq_attendance_emp_date"),
    )


# Create all tables
Base.metadata.create_all(bind=engine)


# ══════════════════════════════════════════════════════════════
#  PYDANTIC SCHEMAS
# ══════════════════════════════════════════════════════════════

EMAIL_RE = re.compile(r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$')


class EmployeeCreate(BaseModel):
    id:         str
    name:       str
    email:      str
    department: str

    @field_validator("id")
    @classmethod
    def validate_id(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Employee ID is required")
        if len(v) > 20:
            raise ValueError("Employee ID must be 20 characters or fewer")
        if not re.match(r'^[A-Za-z0-9_-]+$', v):
            raise ValueError("Employee ID may only contain letters, numbers, hyphens, and underscores")
        return v

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Full name is required")
        if len(v) < 2:
            raise ValueError("Name must be at least 2 characters")
        if len(v) > 100:
            raise ValueError("Name must be 100 characters or fewer")
        return v

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        v = v.strip().lower()
        if not v:
            raise ValueError("Email address is required")
        if not EMAIL_RE.match(v):
            raise ValueError("Invalid email address format")
        return v

    @field_validator("department")
    @classmethod
    def validate_department(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Department is required")
        if len(v) > 100:
            raise ValueError("Department name must be 100 characters or fewer")
        return v


class EmployeeOut(BaseModel):
    id:           str
    name:         str
    email:        str
    department:   str
    created_at:   datetime
    present_days: int = 0

    model_config = {"from_attributes": True}


class AttendanceCreate(BaseModel):
    employee_id: str
    date:        date
    status:      AttendanceStatus

    @field_validator("employee_id")
    @classmethod
    def validate_employee_id(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Employee ID is required")
        return v

    @field_validator("date")
    @classmethod
    def validate_date(cls, v: date) -> date:
        if v > date.today():
            raise ValueError("Cannot mark attendance for a future date")
        return v


class AttendanceOut(BaseModel):
    id:            int
    employee_id:   str
    employee_name: Optional[str] = None
    date:          date
    status:        AttendanceStatus
    created_at:    datetime

    model_config = {"from_attributes": True}


class DashboardOut(BaseModel):
    total_employees:   int
    present_today:     int
    absent_today:      int
    total_departments: int
    attendance_rate:   float


class MessageOut(BaseModel):
    message: str


# ══════════════════════════════════════════════════════════════
#  APP SETUP
# ══════════════════════════════════════════════════════════════

app = FastAPI(
    title="HRMS Lite API",
    description="Lightweight Human Resource Management System — MySQL backend",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],          # Lock down to your frontend domain in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ══════════════════════════════════════════════════════════════
#  DATABASE DEPENDENCY
# ══════════════════════════════════════════════════════════════

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════
#  SEED DATA (runs once on startup if table is empty)
# ══════════════════════════════════════════════════════════════

@app.on_event("startup")
def seed_data():
    db = SessionLocal()
    try:
        if db.query(Employee).count() == 0:
            sample_employees = [
                Employee(id="EMP001", name="Aisha Kapoor",  email="aisha.kapoor@company.com",  department="Engineering"),
                Employee(id="EMP002", name="Marcus Webb",   email="marcus.webb@company.com",   department="Design"),
                Employee(id="EMP003", name="Priya Nair",    email="priya.nair@company.com",    department="Human Resources"),
                Employee(id="EMP004", name="James Okoye",   email="james.okoye@company.com",   department="Finance"),
            ]
            db.add_all(sample_employees)
            db.commit()

        if db.query(Attendance).count() == 0:
            from datetime import timedelta
            today = date.today()
            yesterday = today - timedelta(days=1)
            sample_attendance = [
                Attendance(employee_id="EMP001", date=yesterday, status=AttendanceStatus.present),
                Attendance(employee_id="EMP002", date=yesterday, status=AttendanceStatus.absent),
                Attendance(employee_id="EMP003", date=yesterday, status=AttendanceStatus.present),
                Attendance(employee_id="EMP004", date=yesterday, status=AttendanceStatus.present),
            ]
            db.add_all(sample_attendance)
            db.commit()

    except Exception as e:
        db.rollback()
        print(f"[SEED] Warning: {e}")
    finally:
        db.close()


# ══════════════════════════════════════════════════════════════
#  HELPER
# ══════════════════════════════════════════════════════════════

def get_present_days(db: Session, employee_id: str) -> int:
    return (
        db.query(Attendance)
        .filter(
            Attendance.employee_id == employee_id,
            Attendance.status == AttendanceStatus.present,
        )
        .count()
    )


def enrich_employee(db: Session, emp: Employee) -> EmployeeOut:
    return EmployeeOut(
        id=emp.id,
        name=emp.name,
        email=emp.email,
        department=emp.department,
        created_at=emp.created_at,
        present_days=get_present_days(db, emp.id),
    )


# ══════════════════════════════════════════════════════════════
#  EMPLOYEE ENDPOINTS
# ══════════════════════════════════════════════════════════════

@app.get(
    "/api/employees",
    response_model=List[EmployeeOut],
    summary="List all employees",
    tags=["Employees"],
)
def list_employees(
    department: Optional[str] = Query(None, description="Filter by department"),
    db: Session = Depends(get_db),
):
    """
    Returns all employees ordered by creation date (newest first).
    Optionally filter by department name.
    Each record includes a `present_days` count.
    """
    q = db.query(Employee)
    if department:
        q = q.filter(Employee.department == department)
    employees = q.order_by(Employee.created_at.desc()).all()
    return [enrich_employee(db, e) for e in employees]


@app.post(
    "/api/employees",
    response_model=EmployeeOut,
    status_code=201,
    summary="Add a new employee",
    tags=["Employees"],
)
def create_employee(payload: EmployeeCreate, db: Session = Depends(get_db)):
    """
    Creates a new employee record.

    **Validations:**
    - Employee ID must be unique
    - Email must be unique and valid format
    - All fields are required
    """
    # Duplicate ID check
    if db.query(Employee).filter(Employee.id == payload.id).first():
        raise HTTPException(
            status_code=409,
            detail=f"Employee ID '{payload.id}' already exists. Use a unique ID.",
        )

    # Duplicate email check
    if db.query(Employee).filter(Employee.email == payload.email).first():
        raise HTTPException(
            status_code=409,
            detail=f"Email '{payload.email}' is already registered.",
        )

    employee = Employee(
        id=payload.id,
        name=payload.name,
        email=payload.email,
        department=payload.department,
    )
    db.add(employee)

    try:
        db.commit()
        db.refresh(employee)
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

    return enrich_employee(db, employee)


@app.get(
    "/api/employees/{employee_id}",
    response_model=EmployeeOut,
    summary="Get a single employee",
    tags=["Employees"],
)
def get_employee(employee_id: str, db: Session = Depends(get_db)):
    """Returns a single employee by their ID, including `present_days`."""
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(
            status_code=404,
            detail=f"Employee '{employee_id}' not found.",
        )
    return enrich_employee(db, emp)


@app.delete(
    "/api/employees/{employee_id}",
    status_code=204,
    summary="Delete an employee",
    tags=["Employees"],
)
def delete_employee(employee_id: str, db: Session = Depends(get_db)):
    """
    Permanently deletes an employee record.
    Also removes all their attendance records.
    Returns 204 No Content on success.
    """
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(
            status_code=404,
            detail=f"Employee '{employee_id}' not found.",
        )

    # Delete related attendance records first
    db.query(Attendance).filter(Attendance.employee_id == employee_id).delete()
    db.delete(emp)

    try:
        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

    return None


# ══════════════════════════════════════════════════════════════
#  ATTENDANCE ENDPOINTS
# ══════════════════════════════════════════════════════════════

@app.get(
    "/api/attendance",
    response_model=List[AttendanceOut],
    summary="List attendance records",
    tags=["Attendance"],
)
def list_attendance(
    employee_id:  Optional[str]  = Query(None, description="Filter by employee ID"),
    date_filter:  Optional[date] = Query(None, description="Filter by date (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
):
    """
    Returns attendance records, newest first.
    Supports optional filters by `employee_id` and/or `date_filter`.
    Each record is enriched with the employee's full name.
    """
    q = db.query(Attendance)

    if employee_id:
        # Validate employee exists
        if not db.query(Employee).filter(Employee.id == employee_id).first():
            raise HTTPException(
                status_code=404,
                detail=f"Employee '{employee_id}' not found.",
            )
        q = q.filter(Attendance.employee_id == employee_id)

    if date_filter:
        q = q.filter(Attendance.date == date_filter)

    records = q.order_by(Attendance.date.desc(), Attendance.id.desc()).all()

    # Build a name lookup for all unique employee IDs in results
    emp_ids = {r.employee_id for r in records}
    emp_map = {
        e.id: e.name
        for e in db.query(Employee).filter(Employee.id.in_(emp_ids)).all()
    } if emp_ids else {}

    return [
        AttendanceOut(
            id=r.id,
            employee_id=r.employee_id,
            employee_name=emp_map.get(r.employee_id, "Unknown"),
            date=r.date,
            status=r.status,
            created_at=r.created_at,
        )
        for r in records
    ]


@app.post(
    "/api/attendance",
    response_model=AttendanceOut,
    status_code=201,
    summary="Mark attendance",
    tags=["Attendance"],
)
def mark_attendance(payload: AttendanceCreate, db: Session = Depends(get_db)):
    """
    Marks attendance for an employee on a given date.

    **Validations:**
    - Employee must exist
    - Date cannot be in the future
    - Duplicate attendance for the same employee+date is rejected (HTTP 409)
    """
    # Employee must exist
    emp = db.query(Employee).filter(Employee.id == payload.employee_id).first()
    if not emp:
        raise HTTPException(
            status_code=404,
            detail=f"Employee '{payload.employee_id}' not found.",
        )

    # Duplicate attendance check
    existing = (
        db.query(Attendance)
        .filter(
            Attendance.employee_id == payload.employee_id,
            Attendance.date == payload.date,
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Attendance for {emp.name} on "
                f"{payload.date.strftime('%d %b %Y')} is already marked as '{existing.status}'."
            ),
        )

    record = Attendance(
        employee_id=payload.employee_id,
        date=payload.date,
        status=payload.status,
    )
    db.add(record)

    try:
        db.commit()
        db.refresh(record)
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

    return AttendanceOut(
        id=record.id,
        employee_id=record.employee_id,
        employee_name=emp.name,
        date=record.date,
        status=record.status,
        created_at=record.created_at,
    )


@app.get(
    "/api/attendance/{record_id}",
    response_model=AttendanceOut,
    summary="Get a single attendance record",
    tags=["Attendance"],
)
def get_attendance_record(record_id: int, db: Session = Depends(get_db)):
    """Returns a single attendance record by its ID."""
    record = db.query(Attendance).filter(Attendance.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail=f"Attendance record #{record_id} not found.")
    emp = db.query(Employee).filter(Employee.id == record.employee_id).first()
    return AttendanceOut(
        id=record.id,
        employee_id=record.employee_id,
        employee_name=emp.name if emp else "Unknown",
        date=record.date,
        status=record.status,
        created_at=record.created_at,
    )


@app.delete(
    "/api/attendance/{record_id}",
    status_code=204,
    summary="Delete an attendance record",
    tags=["Attendance"],
)
def delete_attendance_record(record_id: int, db: Session = Depends(get_db)):
    """Deletes a specific attendance record by ID."""
    record = db.query(Attendance).filter(Attendance.id == record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail=f"Attendance record #{record_id} not found.")
    db.delete(record)
    try:
        db.commit()
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    return None


# ══════════════════════════════════════════════════════════════
#  DASHBOARD ENDPOINT
# ══════════════════════════════════════════════════════════════

@app.get(
    "/api/dashboard",
    response_model=DashboardOut,
    summary="Dashboard summary",
    tags=["Dashboard"],
)
def get_dashboard(db: Session = Depends(get_db)):
    """
    Returns today's HR summary:
    - Total employees
    - Present today
    - Absent today
    - Number of distinct departments
    - Attendance rate (%) for today
    """
    today = date.today()

    total_employees = db.query(Employee).count()

    present_today = (
        db.query(Attendance)
        .filter(Attendance.date == today, Attendance.status == AttendanceStatus.present)
        .count()
    )
    absent_today = (
        db.query(Attendance)
        .filter(Attendance.date == today, Attendance.status == AttendanceStatus.absent)
        .count()
    )

    # Distinct department count using MySQL
    total_departments = (
        db.query(Employee.department)
        .distinct()
        .count()
    )

    attendance_rate = (
        round((present_today / total_employees) * 100, 1)
        if total_employees > 0 else 0.0
    )

    return DashboardOut(
        total_employees=total_employees,
        present_today=present_today,
        absent_today=absent_today,
        total_departments=total_departments,
        attendance_rate=attendance_rate,
    )


# ══════════════════════════════════════════════════════════════
#  HEALTH CHECK
# ══════════════════════════════════════════════════════════════

@app.get("/health", tags=["System"], summary="Health check")
def health_check(db: Session = Depends(get_db)):
    """
    Checks API availability and database connectivity.
    Returns 200 if healthy, 503 if database is unreachable.
    """
    try:
        db.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Database unreachable: {str(e)}")

    return {
        "status":   "ok",
        "service":  "HRMS Lite API",
        "version":  "1.0.0",
        "database": db_status,
        "db_engine": "MySQL",
    }


@app.get("/", tags=["System"])
def root():
    return {
        "message": "HRMS Lite API is running",
        "docs":    "/docs",
        "redoc":   "/redoc",
        "health":  "/health",
    }