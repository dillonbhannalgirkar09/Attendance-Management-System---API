from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session as DBSession
from sqlalchemy import func
from ..database import get_db
from ..models import (
    User, UserRole, Institution, Batch, Session, 
    Attendance, AttendanceStatus
)
from ..dependencies import get_monitoring_user

router = APIRouter(prefix="/monitoring", tags=["Monitoring"])

@router.get("/attendance")
def get_all_attendance(
    current_user: User = Depends(get_monitoring_user),
    db: DBSession = Depends(get_db)
):
    """Read-only endpoint for monitoring officer to view all attendance data"""
    
    # Get overall statistics
    total_institutions = db.query(Institution).count()
    total_batches = db.query(Batch).count()
    total_sessions = db.query(Session).count()
    total_students = db.query(User).filter(User.role == UserRole.student).count()
    
    # Get attendance breakdown
    attendance_stats = db.query(
        Attendance.status,
        func.count(Attendance.id).label('count')
    ).group_by(Attendance.status).all()
    
    stats_dict = {stat.status: stat.count for stat in attendance_stats}
    total_attendance = sum(stats_dict.values())
    
    # Calculate attendance rate
    present_count = stats_dict.get(AttendanceStatus.present, 0)
    attendance_rate = (present_count / total_attendance * 100) if total_attendance > 0 else 0
    
    # Get per-institution breakdown
    institution_data = db.query(
        Institution.id,
        Institution.name,
        func.count(Batch.id).label('batch_count')
    ).outerjoin(Batch).group_by(Institution.id, Institution.name).all()
    
    return {
        "overview": {
            "total_institutions": total_institutions,
            "total_batches": total_batches,
            "total_sessions": total_sessions,
            "total_students": total_students,
            "total_attendance_records": total_attendance
        },
        "attendance_breakdown": {
            "present": stats_dict.get(AttendanceStatus.present, 0),
            "absent": stats_dict.get(AttendanceStatus.absent, 0),
            "late": stats_dict.get(AttendanceStatus.late, 0),
            "attendance_rate": round(attendance_rate, 2)
        },
        "institutions": [
            {
                "id": inst.id,
                "name": inst.name,
                "batch_count": inst.batch_count
            }
            for inst in institution_data
        ]
    }

@router.post("/attendance")
@router.put("/attendance")
@router.delete("/attendance")
def monitoring_write_not_allowed():
    """Monitoring officers have read-only access"""
    raise HTTPException(
        status_code=status.HTTP_405_METHOD_NOT_ALLOWED,
        detail="Monitoring officers have read-only access"
    )