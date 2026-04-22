from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
import secrets
from ..database import get_db
from ..schemas import BatchCreate, BatchResponse, InviteResponse, JoinBatchRequest
from ..models import Batch, User, UserRole, BatchInvite, BatchStudent, BatchTrainer
from ..dependencies import get_current_user, require_roles

router = APIRouter(prefix="/batches", tags=["Batches"])

@router.post("", response_model=BatchResponse, status_code=status.HTTP_201_CREATED)
def create_batch(
    batch_data: BatchCreate,
    current_user: User = Depends(require_roles([UserRole.trainer, UserRole.institution])),
    db: Session = Depends(get_db)
):
    # Verify institution access
    if current_user.role == UserRole.trainer:
        if current_user.institution_id != batch_data.institution_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot create batch for different institution"
            )
    
    new_batch = Batch(
        name=batch_data.name,
        institution_id=batch_data.institution_id
    )
    
    db.add(new_batch)
    db.commit()
    db.refresh(new_batch)
    
    # If trainer creates batch, auto-assign them
    if current_user.role == UserRole.trainer:
        batch_trainer = BatchTrainer(
            batch_id=new_batch.id,
            trainer_id=current_user.id
        )
        db.add(batch_trainer)
        db.commit()
    
    return new_batch

@router.post("/{batch_id}/invite", response_model=InviteResponse)
def create_invite(
    batch_id: int,
    current_user: User = Depends(require_roles([UserRole.trainer])),
    db: Session = Depends(get_db)
):
    # Verify batch exists
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Batch not found"
        )
    
    # Verify trainer is assigned to batch
    is_assigned = db.query(BatchTrainer).filter(
        BatchTrainer.batch_id == batch_id,
        BatchTrainer.trainer_id == current_user.id
    ).first()
    
    if not is_assigned:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not assigned to this batch"
        )
    
    # Generate invite token
    token = secrets.token_urlsafe(32)
    expires_at = datetime.utcnow() + timedelta(days=7)
    
    invite = BatchInvite(
        batch_id=batch_id,
        token=token,
        created_by=current_user.id,
        expires_at=expires_at,
        used=False
    )
    
    db.add(invite)
    db.commit()
    db.refresh(invite)
    
    return {
        "token": invite.token,
        "expires_at": invite.expires_at,
        "batch_id": batch_id
    }

@router.post("/join")
def join_batch(
    request: JoinBatchRequest,
    current_user: User = Depends(require_roles([UserRole.student])),
    db: Session = Depends(get_db)
):
    # Find invite
    invite = db.query(BatchInvite).filter(BatchInvite.token == request.token).first()
    
    if not invite:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invalid invite token"
        )
    
    # Check if expired
    if invite.expires_at < datetime.utcnow():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invite token has expired"
        )
    
    # Check if already used
    if invite.used:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invite token has already been used"
        )
    
    # Check if already enrolled
    existing = db.query(BatchStudent).filter(
        BatchStudent.batch_id == invite.batch_id,
        BatchStudent.student_id == current_user.id
    ).first()
    
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Already enrolled in this batch"
        )
    
    # Add student to batch
    batch_student = BatchStudent(
        batch_id=invite.batch_id,
        student_id=current_user.id
    )
    
    db.add(batch_student)
    
    # Mark invite as used
    invite.used = True
    
    db.commit()
    
    return {"message": "Successfully joined batch", "batch_id": invite.batch_id}

@router.get("/{batch_id}/summary")
def get_batch_summary(
    batch_id: int,
    current_user: User = Depends(require_roles([UserRole.institution])),
    db: Session = Depends(get_db)
):
    from sqlalchemy import func
    from ..models import Session as SessionModel, Attendance, AttendanceStatus
    
    # Verify batch exists and belongs to user's institution
    batch = db.query(Batch).filter(Batch.id == batch_id).first()
    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Batch not found"
        )
    
    if batch.institution_id != current_user.institution_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot view batch from different institution"
        )
    
    # Get attendance stats
    total_sessions = db.query(SessionModel).filter(SessionModel.batch_id == batch_id).count()
    total_students = db.query(BatchStudent).filter(BatchStudent.batch_id == batch_id).count()
    
    attendance_stats = db.query(
        Attendance.status,
        func.count(Attendance.id).label('count')
    ).join(SessionModel).filter(
        SessionModel.batch_id == batch_id
    ).group_by(Attendance.status).all()
    
    stats_dict = {stat.status: stat.count for stat in attendance_stats}
    
    total_attendance = sum(stats_dict.values())
    attendance_rate = (stats_dict.get(AttendanceStatus.present, 0) / total_attendance * 100) if total_attendance > 0 else 0
    
    return {
        "batch_id": batch_id,
        "batch_name": batch.name,
        "total_sessions": total_sessions,
        "total_students": total_students,
        "present_count": stats_dict.get(AttendanceStatus.present, 0),
        "absent_count": stats_dict.get(AttendanceStatus.absent, 0),
        "late_count": stats_dict.get(AttendanceStatus.late, 0),
        "attendance_rate": round(attendance_rate, 2)
    }