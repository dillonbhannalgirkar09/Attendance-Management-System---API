from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session as DBSession
from datetime import datetime, date as date_type
from ..database import get_db
from ..schemas import AttendanceMark
from ..models import Attendance, User, UserRole, Session, BatchStudent
from ..dependencies import get_current_user, require_roles

router = APIRouter(prefix="/attendance", tags=["Attendance"])

@router.post("/mark", status_code=status.HTTP_201_CREATED)
def mark_attendance(
    attendance_data: AttendanceMark,
    current_user: User = Depends(require_roles([UserRole.student])),
    db: DBSession = Depends(get_db)
):
    # Verify session exists
    session = db.query(Session).filter(Session.id == attendance_data.session_id).first()
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found"
        )
    
    # Verify student is enrolled in batch
    is_enrolled = db.query(BatchStudent).filter(
        BatchStudent.batch_id == session.batch_id,
        BatchStudent.student_id == current_user.id
    ).first()
    
    if not is_enrolled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not enrolled in this batch"
        )
    
    # Check if attendance already marked
    existing = db.query(Attendance).filter(
        Attendance.session_id == attendance_data.session_id,
        Attendance.student_id == current_user.id
    ).first()
    
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Attendance already marked for this session"
        )
    
    # Check if session is active (on the same day)
    today = date_type.today()
    if session.date != today:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Can only mark attendance for today's sessions"
        )
    
    # Create attendance record
    attendance = Attendance(
        session_id=attendance_data.session_id,
        student_id=current_user.id,
        status=attendance_data.status
    )
    
    db.add(attendance)
    db.commit()
    db.refresh(attendance)
    
    return {
        "message": "Attendance marked successfully",
        "attendance_id": attendance.id,
        "status": attendance.status
    }