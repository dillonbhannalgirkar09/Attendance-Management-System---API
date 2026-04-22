from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session as DBSession
from ..database import get_db
from ..schemas import SessionCreate, SessionResponse, AttendanceResponse
from ..models import Session, User, UserRole, BatchTrainer, Attendance, BatchStudent
from ..dependencies import get_current_user, require_roles

router = APIRouter(prefix="/sessions", tags=["Sessions"])

@router.post("", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
def create_session(
    session_data: SessionCreate,
    current_user: User = Depends(require_roles([UserRole.trainer])),
    db: DBSession = Depends(get_db)
):
    # Verify trainer is assigned to batch
    is_assigned = db.query(BatchTrainer).filter(
        BatchTrainer.batch_id == session_data.batch_id,
        BatchTrainer.trainer_id == current_user.id
    ).first()
    
    if not is_assigned:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not assigned to this batch"
        )
    
    # Validate times
    if session_data.end_time <= session_data.start_time:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="End time must be after start time"
        )
    
    new_session = Session(
        batch_id=session_data.batch_id,
        trainer_id=current_user.id,
        title=session_data.title,
        date=session_data.date,
        start_time=session_data.start_time,
        end_time=session_data.end_time
    )
    
    db.add(new_session)
    db.commit()
    db.refresh(new_session)
    
    return new_session

@router.get("/{session_id}/attendance", response_model=list[AttendanceResponse])
def get_session_attendance(
    session_id: int,
    current_user: User = Depends(require_roles([UserRole.trainer])),
    db: DBSession = Depends(get_db)
):
    # Verify session exists
    session = db.query(Session).filter(Session.id == session_id).first()
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found"
        )
    
    # Verify trainer is assigned to batch
    is_assigned = db.query(BatchTrainer).filter(
        BatchTrainer.batch_id == session.batch_id,
        BatchTrainer.trainer_id == current_user.id
    ).first()
    
    if not is_assigned:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not assigned to this batch"
        )
    
    # Get attendance records
    attendance_records = db.query(Attendance, User.name).join(
        User, Attendance.student_id == User.id
    ).filter(
        Attendance.session_id == session_id
    ).all()
    
    return [
        {
            "id": record.Attendance.id,
            "session_id": record.Attendance.session_id,
            "student_id": record.Attendance.student_id,
            "student_name": record.name,
            "status": record.Attendance.status,
            "marked_at": record.Attendance.marked_at
        }
        for record in attendance_records
    ]