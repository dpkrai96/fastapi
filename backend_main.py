from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import create_engine, Column, String, Date, Enum as SAEnum, Integer, DateTime, func
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from pydantic import BaseModel, EmailStr, validator
from datetime import date, datetime
from typing import Optional, List
import enum
import os
import re

# ── Database Setup ─────────────────────────────────────────────────────────────
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./hrms.db")

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ── Models ─────────────────────────────────────────────────────────────────────
class AttendanceStatus(str, enum.Enum):
    present = "Present"
    absent = "Absent"


class Employee(Base):
    __tablename__ = "employees"
    id = Column(String(20), primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(150), unique=True, nullable=False)
    department = Column(String(100), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class Attendance(Base):
    __tablename__ = "attendance"
    id = Column(Integer, primary_key=True, autoincrement=True)
    employee_id = Column(String(20), nullable=False, index=True)
    date = Column(Date, nullable=False)
    status = Column(SAEnum(AttendanceStatus), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)


Base.metadata.create_all(bind=engine)


# ── Pydantic Schemas ────────────────────────────────────────────────────────────
class EmployeeCreate(BaseModel):
    id: str
    name: str
    email: str
    department: str

    @validator("id")
    def validate_id(cls, v):
        v = v.strip()
        if not v:
            raise ValueError("Employee ID is required")
        if len(v) > 20:
            raise ValueError("Employee ID must be 20 characters or less")
        return v

    @validator("name")
    def validate_name(cls, v):
        v = v.strip()
        if not v:
            raise ValueError("Full name is required")
        if len(v) < 2:
            raise ValueError("Name must be at least 2 characters")
        return v

    @validator("email")
    def validate_email(cls, v):
        v = v.strip().lower()
        pattern = r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$'
        if not re.match(pattern, v):
            raise ValueError("Invalid email address format")
        return v

    @validator("department")
    def validate_department(cls, v):
        v = v.strip()
        if not v:
            raise ValueError("Department is required")
        return v


class EmployeeOut(BaseModel):
    id: str
    name: str
    email: str
    department: str
    created_at: datetime
    present_days: Optional[int] = 0

    class Config:
        orm_mode = True


class AttendanceCreate(BaseModel):
    employee_id: str
    date: date
    status: AttendanceStatus

    @validator("employee_id")
    def validate_employee_id(cls, v):
        if not v.strip():
            raise ValueError("Employee ID is required")
        return v.strip()


class AttendanceOut(BaseModel):
    id: int
    employee_id: str
    employee_name: Optional[str] = None
    date: date
    status: AttendanceStatus
    created_at: datetime

    class Config:
        orm_mode = True


class DashboardOut(BaseModel):
    total_employees: int
    present_today: int
    absent_today: int
    total_departments: int
    attendance_rate: float


# ── App & CORS ─────────────────────────────────────────────────────────────────
app = FastAPI(
    title="HRMS Lite API",
    description="Lightweight Human Resource Management System",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify your frontend domain
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Dependency ─────────────────────────────────────────────────────────────────
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ── Seed data on startup ───────────────────────────────────────────────────────
@app.on_event("startup")
def seed_data():
    db = SessionLocal()
    try:
        if db.query(Employee).count() == 0:
            employees = [
                Employee(id="EMP001", name="Aisha Kapoor", email="aisha.kapoor@company.com", department="Engineering"),
                Employee(id="EMP002", name="Marcus Webb", email="marcus.webb@company.com", department="Design"),
                Employee(id="EMP003", name="Priya Nair", email="priya.nair@company.com", department="Human Resources"),
                Employee(id="EMP004", name="James Okoye", email="james.okoye@company.com", department="Finance"),
            ]
            db.add_all(employees)
            db.commit()
    finally:
        db.close()


# ── Employee Endpoints ─────────────────────────────────────────────────────────
@app.get("/api/employees", response_model=List[EmployeeOut])
def list_employees(db: Session = Depends(get_db)):
    employees = db.query(Employee).order_by(Employee.created_at.desc()).all()
    result = []
    for emp in employees:
        present_days = db.query(Attendance).filter(
            Attendance.employee_id == emp.id,
            Attendance.status == AttendanceStatus.present
        ).count()
        emp_out = EmployeeOut(
            id=emp.id, name=emp.name, email=emp.email,
            department=emp.department, created_at=emp.created_at,
            present_days=present_days
        )
        result.append(emp_out)
    return result


@app.post("/api/employees", response_model=EmployeeOut, status_code=201)
def create_employee(payload: EmployeeCreate, db: Session = Depends(get_db)):
    # Check duplicate ID
    if db.query(Employee).filter(Employee.id == payload.id).first():
        raise HTTPException(status_code=409, detail=f"Employee ID '{payload.id}' already exists")
    # Check duplicate email
    if db.query(Employee).filter(Employee.email == payload.email).first():
        raise HTTPException(status_code=409, detail=f"Email '{payload.email}' is already registered")

    employee = Employee(**payload.dict())
    db.add(employee)
    db.commit()
    db.refresh(employee)
    return EmployeeOut(**{**employee.__dict__, "present_days": 0})


@app.get("/api/employees/{employee_id}", response_model=EmployeeOut)
def get_employee(employee_id: str, db: Session = Depends(get_db)):
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail=f"Employee '{employee_id}' not found")
    present_days = db.query(Attendance).filter(
        Attendance.employee_id == emp.id,
        Attendance.status == AttendanceStatus.present
    ).count()
    return EmployeeOut(**{**emp.__dict__, "present_days": present_days})


@app.delete("/api/employees/{employee_id}", status_code=204)
def delete_employee(employee_id: str, db: Session = Depends(get_db)):
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail=f"Employee '{employee_id}' not found")
    db.delete(emp)
    db.commit()
    return None


# ── Attendance Endpoints ───────────────────────────────────────────────────────
@app.get("/api/attendance", response_model=List[AttendanceOut])
def list_attendance(
    employee_id: Optional[str] = None,
    date_filter: Optional[date] = None,
    db: Session = Depends(get_db)
):
    query = db.query(Attendance)
    if employee_id:
        query = query.filter(Attendance.employee_id == employee_id)
    if date_filter:
        query = query.filter(Attendance.date == date_filter)

    records = query.order_by(Attendance.date.desc()).all()

    # Enrich with employee names
    result = []
    for r in records:
        emp = db.query(Employee).filter(Employee.id == r.employee_id).first()
        result.append(AttendanceOut(
            id=r.id, employee_id=r.employee_id,
            employee_name=emp.name if emp else "Unknown",
            date=r.date, status=r.status, created_at=r.created_at
        ))
    return result


@app.post("/api/attendance", response_model=AttendanceOut, status_code=201)
def mark_attendance(payload: AttendanceCreate, db: Session = Depends(get_db)):
    # Validate employee exists
    emp = db.query(Employee).filter(Employee.id == payload.employee_id).first()
    if not emp:
        raise HTTPException(status_code=404, detail=f"Employee '{payload.employee_id}' not found")

    # Check duplicate attendance for same day
    existing = db.query(Attendance).filter(
        Attendance.employee_id == payload.employee_id,
        Attendance.date == payload.date
    ).first()
    if existing:
        raise HTTPException(
            status_code=409,
            detail=f"Attendance for {emp.name} on {payload.date} is already marked"
        )

    record = Attendance(**payload.dict())
    db.add(record)
    db.commit()
    db.refresh(record)
    return AttendanceOut(
        id=record.id, employee_id=record.employee_id,
        employee_name=emp.name, date=record.date,
        status=record.status, created_at=record.created_at
    )


# ── Dashboard Endpoint ─────────────────────────────────────────────────────────
@app.get("/api/dashboard", response_model=DashboardOut)
def get_dashboard(db: Session = Depends(get_db)):
    today = date.today()
    total_employees = db.query(Employee).count()
    present_today = db.query(Attendance).filter(
        Attendance.date == today,
        Attendance.status == AttendanceStatus.present
    ).count()
    absent_today = db.query(Attendance).filter(
        Attendance.date == today,
        Attendance.status == AttendanceStatus.absent
    ).count()
    departments = db.query(Employee.department).distinct().count()
    rate = round((present_today / total_employees * 100) if total_employees > 0 else 0, 1)

    return DashboardOut(
        total_employees=total_employees,
        present_today=present_today,
        absent_today=absent_today,
        total_departments=departments,
        attendance_rate=rate
    )


@app.get("/health")
def health():
    return {"status": "ok", "service": "HRMS Lite API"}
