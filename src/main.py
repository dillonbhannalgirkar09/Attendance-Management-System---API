from fastapi import FastAPI, Request, status, Depends, HTTPException
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DBSession
from sqlalchemy import func

from .database import engine, Base, get_db
from .routers import auth, batches, sessions, attendance, monitoring
from .config import get_settings
from .models import (
    User, UserRole, Institution, Batch, 
    Session as SessionModel, Attendance, AttendanceStatus
)
from .dependencies import require_roles

# Create tables
Base.metadata.create_all(bind=engine)

settings = get_settings()

app = FastAPI(
    title="SkillBridge Attendance API",
    description="Attendance management system for SkillBridge programme",
    version="1.0.0"
)

# Include routers
app.include_router(auth.router)
app.include_router(batches.router)
app.include_router(sessions.router)
app.include_router(attendance.router)
app.include_router(monitoring.router)

# Custom exception handlers
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "detail": "Validation error",
            "errors": exc.errors()
        }
    )

@app.exception_handler(IntegrityError)
async def integrity_exception_handler(request: Request, exc: IntegrityError):
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={
            "detail": "Referenced resource not found or constraint violation"
        }
    )

@app.get("/")
def root():
    return {
        "message": "SkillBridge Attendance API",
        "version": "1.0.0",
        "status": "running"
    }

@app.get("/health")
def health_check():
    return {"status": "healthy"}


# Programme Manager Endpoints
@app.get("/institutions/{institution_id}/summary")
def get_institution_summary(
    institution_id: int,
    current_user: User = Depends(require_roles([UserRole.programme_manager])),
    db: DBSession = Depends(get_db)
):
    """Programme Manager: View summary for a specific institution"""
    
    # Verify institution exists
    institution = db.query(Institution).filter(Institution.id == institution_id).first()
    if not institution:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Institution not found"
        )
    
    # Get batches in institution
    batches = db.query(Batch).filter(Batch.institution_id == institution_id).all()
    batch_ids = [b.id for b in batches]
    
    if not batch_ids:
        return {
            "institution_id": institution_id,
            "institution_name": institution.name,
            "total_batches": 0,
            "total_sessions": 0,
            "present_count": 0,
            "absent_count": 0,
            "late_count": 0,
            "attendance_rate": 0.0
        }
    
    # Get sessions for these batches
    total_sessions = db.query(SessionModel).filter(
        SessionModel.batch_id.in_(batch_ids)
    ).count()
    
    # Get attendance stats
    attendance_stats = db.query(
        Attendance.status,
        func.count(Attendance.id).label('count')
    ).join(SessionModel).filter(
        SessionModel.batch_id.in_(batch_ids)
    ).group_by(Attendance.status).all()
    
    stats_dict = {stat.status: stat.count for stat in attendance_stats}
    total_attendance = sum(stats_dict.values())
    attendance_rate = (
        stats_dict.get(AttendanceStatus.present, 0) / total_attendance * 100
    ) if total_attendance > 0 else 0
    
    return {
        "institution_id": institution_id,
        "institution_name": institution.name,
        "total_batches": len(batches),
        "total_sessions": total_sessions,
        "present_count": stats_dict.get(AttendanceStatus.present, 0),
        "absent_count": stats_dict.get(AttendanceStatus.absent, 0),
        "late_count": stats_dict.get(AttendanceStatus.late, 0),
        "attendance_rate": round(attendance_rate, 2)
    }


@app.get("/programme/summary")
def get_programme_summary(
    current_user: User = Depends(require_roles([UserRole.programme_manager])),
    db: DBSession = Depends(get_db)
):
    """Programme Manager: View programme-wide summary"""
    
    # Get all statistics
    total_institutions = db.query(Institution).count()
    total_batches = db.query(Batch).count()
    total_sessions = db.query(SessionModel).count()
    total_students = db.query(User).filter(User.role == UserRole.student).count()
    
    # Get attendance stats
    attendance_stats = db.query(
        Attendance.status,
        func.count(Attendance.id).label('count')
    ).group_by(Attendance.status).all()
    
    stats_dict = {stat.status: stat.count for stat in attendance_stats}
    total_attendance = sum(stats_dict.values())
    attendance_rate = (
        stats_dict.get(AttendanceStatus.present, 0) / total_attendance * 100
    ) if total_attendance > 0 else 0
    
    return {
        "programme_overview": {
            "total_institutions": total_institutions,
            "total_batches": total_batches,
            "total_sessions": total_sessions,
            "total_students": total_students
        },
        "attendance_summary": {
            "total_records": total_attendance,
            "present_count": stats_dict.get(AttendanceStatus.present, 0),
            "absent_count": stats_dict.get(AttendanceStatus.absent, 0),
            "late_count": stats_dict.get(AttendanceStatus.late, 0),
            "attendance_rate": round(attendance_rate, 2)
        }
    }