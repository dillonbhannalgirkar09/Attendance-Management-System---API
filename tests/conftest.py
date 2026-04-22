import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from src.main import app
from src.database import Base, get_db
from src.models import User, UserRole
from src.auth import get_password_hash

# Use SQLite for testing
SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(scope="function")
def db():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)

@pytest.fixture(scope="function")
def client(db):
    def override_get_db():
        try:
            yield db
        finally:
            pass
    
    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()

@pytest.fixture
def test_student(db):
    student = User(
        name="Test Student",
        email="teststudent@test.com",
        hashed_password=get_password_hash("password123"),
        role=UserRole.student
    )
    db.add(student)
    db.commit()
    db.refresh(student)
    return student

@pytest.fixture
def test_trainer(db):
    from src.models import Institution
    
    institution = Institution(name="Test Institution")
    db.add(institution)
    db.commit()
    
    trainer = User(
        name="Test Trainer",
        email="testtrainer@test.com",
        hashed_password=get_password_hash("password123"),
        role=UserRole.trainer,
        institution_id=institution.id
    )
    db.add(trainer)
    db.commit()
    db.refresh(trainer)
    return trainer