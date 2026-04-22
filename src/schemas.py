from pydantic import BaseModel, EmailStr, Field
from datetime import datetime, date, time
from typing import Optional, List
from .models import UserRole, AttendanceStatus

# Auth Schemas
class UserSignup(BaseModel):
    name: str
    email: EmailStr
    password: str
    role: UserRole
    institution_id: Optional[int] = None

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"

class TokenData(BaseModel):
    user_id: int
    role: UserRole
    institution_id: Optional[int] = None

class MonitoringTokenRequest(BaseModel):
    key: str

# Batch Schemas
class BatchCreate(BaseModel):
    name: str
    institution_id: int

class BatchResponse(BaseModel):
    id: int
    name: str
    institution_id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

class InviteResponse(BaseModel):
    token: str
    expires_at: datetime
    batch_id: int

class JoinBatchRequest(BaseModel):
    token: str

# Session Schemas
class SessionCreate(BaseModel):
    batch_id: int
    title: str
    date: date
    start_time: time
    end_time: time

class SessionResponse(BaseModel):
    id: int
    batch_id: int
    trainer_id: int
    title: str
    date: date
    start_time: time
    end_time: time
    created_at: datetime
    
    class Config:
        from_attributes = True

# Attendance Schemas
class AttendanceMark(BaseModel):
    session_id: int
    status: AttendanceStatus

class AttendanceResponse(BaseModel):
    id: int
    session_id: int
    student_id: int
    student_name: str
    status: AttendanceStatus
    marked_at: datetime

class AttendanceSummary(BaseModel):
    total_sessions: int
    total_students: int
    present_count: int
    absent_count: int
    late_count: int
    attendance_rate: float