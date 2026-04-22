import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.database import SessionLocal, engine
from src.models import (
    Base, User, Institution, Batch, BatchTrainer, BatchStudent,
    Session, Attendance, UserRole, AttendanceStatus
)
from src.auth import get_password_hash
from datetime import datetime, date, time, timedelta
import random

def seed_database():
    # Create tables
    Base.metadata.create_all(bind=engine)
    
    db = SessionLocal()
    
    try:
        # Clear existing data
        db.query(Attendance).delete()
        db.query(Session).delete()
        db.query(BatchStudent).delete()
        db.query(BatchTrainer).delete()
        db.query(Batch).delete()
        db.query(User).delete()
        db.query(Institution).delete()
        db.commit()
        
        print("Creating institutions...")
        institutions = [
            Institution(name="Tech Skills Institute"),
            Institution(name="Digital Learning Center")
        ]
        db.add_all(institutions)
        db.commit()
        
        print("Creating users...")
        # Create monitoring officer
        monitoring_officer = User(
            name="Monitor Admin",
            email="monitor@skillbridge.org",
            hashed_password=get_password_hash("monitor123"),
            role=UserRole.monitoring_officer
        )
        
        # Create programme manager
        programme_manager = User(
            name="Programme Manager",
            email="pm@skillbridge.org",
            hashed_password=get_password_hash("pm123"),
            role=UserRole.programme_manager
        )
        
        # Create institution users
        institution_users = [
            User(
                name="Institution Admin 1",
                email="inst1@skillbridge.org",
                hashed_password=get_password_hash("inst123"),
                role=UserRole.institution,
                institution_id=institutions[0].id
            ),
            User(
                name="Institution Admin 2",
                email="inst2@skillbridge.org",
                hashed_password=get_password_hash("inst123"),
                role=UserRole.institution,
                institution_id=institutions[1].id
            )
        ]
        
        # Create trainers
        trainers = [
            User(
                name=f"Trainer {i}",
                email=f"trainer{i}@skillbridge.org",
                hashed_password=get_password_hash("trainer123"),
                role=UserRole.trainer,
                institution_id=institutions[i % 2].id
            )
            for i in range(1, 5)
        ]
        
        # Create students
        students = [
            User(
                name=f"Student {i}",
                email=f"student{i}@skillbridge.org",
                hashed_password=get_password_hash("student123"),
                role=UserRole.student
            )
            for i in range(1, 16)
        ]
        
        db.add_all([monitoring_officer, programme_manager] + institution_users + trainers + students)
        db.commit()
        
        print("Creating batches...")
        batches = [
            Batch(name="Python Fundamentals", institution_id=institutions[0].id),
            Batch(name="Web Development", institution_id=institutions[0].id),
            Batch(name="Data Science", institution_id=institutions[1].id)
        ]
        db.add_all(batches)
        db.commit()
        
        print("Assigning trainers to batches...")
        batch_trainers = [
            BatchTrainer(batch_id=batches[0].id, trainer_id=trainers[0].id),
            BatchTrainer(batch_id=batches[1].id, trainer_id=trainers[1].id),
            BatchTrainer(batch_id=batches[2].id, trainer_id=trainers[2].id),
            BatchTrainer(batch_id=batches[0].id, trainer_id=trainers[3].id)  # Multiple trainers
        ]
        db.add_all(batch_trainers)
        db.commit()
        
        print("Enrolling students...")
        batch_students = []
        # Batch 1: 5 students
        for i in range(5):
            batch_students.append(BatchStudent(batch_id=batches[0].id, student_id=students[i].id))
        
        # Batch 2: 5 students
        for i in range(5, 10):
            batch_students.append(BatchStudent(batch_id=batches[1].id, student_id=students[i].id))
        
        # Batch 3: 5 students
        for i in range(10, 15):
            batch_students.append(BatchStudent(batch_id=batches[2].id, student_id=students[i].id))
        
        db.add_all(batch_students)
        db.commit()
        
        print("Creating sessions...")
        sessions = []
        today = date.today()
        
        for batch_idx, batch in enumerate(batches):
            trainer_id = batch_trainers[batch_idx].trainer_id
            for day_offset in range(8):
                session_date = today - timedelta(days=day_offset)
                sessions.append(
                    Session(
                        batch_id=batch.id,
                        trainer_id=trainer_id,
                        title=f"Session {day_offset + 1}",
                        date=session_date,
                        start_time=time(9, 0),
                        end_time=time(12, 0)
                    )
                )
        
        db.add_all(sessions)
        db.commit()
        
        print("Creating attendance records...")
        attendance_records = []
        statuses = [AttendanceStatus.present, AttendanceStatus.absent, AttendanceStatus.late]
        
        for session in sessions:
            # Get students in this session's batch
            session_students = db.query(BatchStudent).filter(
                BatchStudent.batch_id == session.batch_id
            ).all()
            
            for bs in session_students:
                # 70% present, 20% absent, 10% late
                status = random.choices(
                    statuses,
                    weights=[70, 20, 10]
                )[0]
                
                attendance_records.append(
                    Attendance(
                        session_id=session.id,
                        student_id=bs.student_id,
                        status=status,
                        marked_at=datetime.combine(session.date, session.start_time)
                    )
                )
        
        db.add_all(attendance_records)
        db.commit()
        
        print("\n✅ Database seeded successfully!")
        print("\n📊 Summary:")
        print(f"  - Institutions: {len(institutions)}")
        print(f"  - Trainers: {len(trainers)}")
        print(f"  - Students: {len(students)}")
        print(f"  - Batches: {len(batches)}")
        print(f"  - Sessions: {len(sessions)}")
        print(f"  - Attendance Records: {len(attendance_records)}")
        
        print("\n🔑 Test Accounts:")
        print("  Monitoring Officer: monitor@skillbridge.org / monitor123")
        print("  Programme Manager: pm@skillbridge.org / pm123")
        print("  Institution 1: inst1@skillbridge.org / inst123")
        print("  Trainer 1: trainer1@skillbridge.org / trainer123")
        print("  Student 1: student1@skillbridge.org / student123")
        
    except Exception as e:
        print(f"Error seeding database: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    seed_database()