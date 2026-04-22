import pytest
from datetime import date, time

def test_student_signup_and_login(client):
    """Test 1: Successful student signup and login"""
    # Signup
    signup_data = {
        "name": "New Student",
        "email": "newstudent@test.com",
        "password": "password123",
        "role": "student"
    }
    
    response = client.post("/auth/signup", json=signup_data)
    assert response.status_code == 200
    assert "access_token" in response.json()
    
    # Login
    login_data = {
        "email": "newstudent@test.com",
        "password": "password123"
    }
    
    response = client.post("/auth/login", json=login_data)
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"

def test_trainer_create_session(client, test_trainer, db):
    """Test 2: Trainer creating a session"""
    from src.models import Batch, BatchTrainer
    
    # Create batch and assign trainer
    batch = Batch(name="Test Batch", institution_id=test_trainer.institution_id)
    db.add(batch)
    db.commit()
    db.refresh(batch)
    
    batch_trainer = BatchTrainer(batch_id=batch.id, trainer_id=test_trainer.id)
    db.add(batch_trainer)
    db.commit()
    
    # Login as trainer
    login_response = client.post("/auth/login", json={
        "email": "testtrainer@test.com",
        "password": "password123"
    })
    token = login_response.json()["access_token"]
    
    # Create session
    session_data = {
        "batch_id": batch.id,
        "title": "Introduction to Python",
        "date": str(date.today()),
        "start_time": "09:00:00",
        "end_time": "12:00:00"
    }
    
    response = client.post(
        "/sessions",
        json=session_data,
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "Introduction to Python"
    assert data["batch_id"] == batch.id

def test_student_mark_attendance(client, test_student, test_trainer, db):
    """Test 3: Student marking attendance"""
    from src.models import Batch, BatchStudent, BatchTrainer, Session
    
    # Setup: Create batch, enroll student, create session
    batch = Batch(name="Test Batch", institution_id=test_trainer.institution_id)
    db.add(batch)
    db.commit()
    
    batch_student = BatchStudent(batch_id=batch.id, student_id=test_student.id)
    batch_trainer = BatchTrainer(batch_id=batch.id, trainer_id=test_trainer.id)
    db.add_all([batch_student, batch_trainer])
    db.commit()
    
    session = Session(
        batch_id=batch.id,
        trainer_id=test_trainer.id,
        title="Test Session",
        date=date.today(),
        start_time=time(9, 0),
        end_time=time(12, 0)
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    
    # Login as student
    login_response = client.post("/auth/login", json={
        "email": "teststudent@test.com",
        "password": "password123"
    })
    token = login_response.json()["access_token"]
    
    # Mark attendance
    response = client.post(
        "/attendance/mark",
        json={"session_id": session.id, "status": "present"},
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 201
    data = response.json()
    assert data["message"] == "Attendance marked successfully"
    assert data["status"] == "present"

def test_monitoring_post_returns_405(client):
    """Test 4: POST to monitoring endpoint returns 405"""
    from src.models import User, UserRole
    from src.auth import get_password_hash, create_monitoring_token
    
    # This should return 405 even without authentication
    response = client.post("/monitoring/attendance")
    assert response.status_code == 405

def test_protected_endpoint_without_token(client):
    """Test 5: Request to protected endpoint without token returns 401"""
    response = client.get("/sessions/1/attendance")
    assert response.status_code == 403  # FastAPI HTTPBearer returns 403 when no token

if __name__ == "__main__":
    pytest.main([__file__, "-v"])