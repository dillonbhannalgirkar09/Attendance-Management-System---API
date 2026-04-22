from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import timedelta
from ..database import get_db
from ..schemas import UserSignup, UserLogin, Token, MonitoringTokenRequest
from ..models import User, UserRole
from ..auth import verify_password, get_password_hash, create_access_token, create_monitoring_token
from ..dependencies import get_current_user
from ..config import get_settings

router = APIRouter(prefix="/auth", tags=["Authentication"])
settings = get_settings()

@router.post("/signup", response_model=Token)
def signup(user_data: UserSignup, db: Session = Depends(get_db)):
    # Check if user already exists
    existing_user = db.query(User).filter(User.email == user_data.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Create new user
    hashed_password = get_password_hash(user_data.password)
    new_user = User(
        name=user_data.name,
        email=user_data.email,
        hashed_password=hashed_password,
        role=user_data.role,
        institution_id=user_data.institution_id
    )
    
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    # Create access token
    access_token = create_access_token(
        data={
            "user_id": new_user.id,
            "role": new_user.role.value,
            "institution_id": new_user.institution_id
        }
    )
    
    return {"access_token": access_token, "token_type": "bearer"}

@router.post("/login", response_model=Token)
def login(user_data: UserLogin, db: Session = Depends(get_db)):
    # Find user
    user = db.query(User).filter(User.email == user_data.email).first()
    
    if not user or not verify_password(user_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password"
        )
    
    # Create access token
    access_token = create_access_token(
        data={
            "user_id": user.id,
            "role": user.role.value,
            "institution_id": user.institution_id
        }
    )
    
    return {"access_token": access_token, "token_type": "bearer"}

@router.post("/monitoring-token", response_model=Token)
def get_monitoring_token(
    request: MonitoringTokenRequest,
    current_user: User = Depends(get_current_user)
):
    # Verify user is monitoring officer
    if current_user.role != UserRole.monitoring_officer:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Monitoring Officers can request monitoring tokens"
        )
    
    # Verify API key
    if request.key != settings.monitoring_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key"
        )
    
    # Create monitoring token
    monitoring_token = create_monitoring_token(
        user_id=current_user.id,
        role=current_user.role
    )
    
    return {"access_token": monitoring_token, "token_type": "bearer"}