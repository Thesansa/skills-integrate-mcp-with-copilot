"""
High School Management System API

A super simple FastAPI application that allows students to view and sign up
for extracurricular activities at Mergington High School.
"""

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
import os
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
import os
from pathlib import Path
from typing import List

# Database imports
from sqlalchemy import create_engine, Column, Integer, String, ForeignKey, Text
from sqlalchemy.orm import sessionmaker, declarative_base, relationship


app = FastAPI(title="Mergington High School API",
              description="API for viewing and signing up for extracurricular activities")

# Mount the static files directory
current_dir = Path(__file__).parent
app.mount("/static", StaticFiles(directory=os.path.join(Path(__file__).parent,
          "static")), name="static")


# --- Persistence setup (SQLite + SQLAlchemy) ---
BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data.db"
DB_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(DB_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


class Activity(Base):
    __tablename__ = "activities"
    id = Column(Integer, primary_key=True)
    name = Column(String, unique=True, index=True, nullable=False)
    description = Column(Text, default="")
    schedule = Column(String, default="")
    max_participants = Column(Integer, default=0)
    registrations = relationship("Registration", back_populates="activity", cascade="all, delete-orphan")


class Registration(Base):
    __tablename__ = "registrations"
    id = Column(Integer, primary_key=True)
    activity_id = Column(Integer, ForeignKey("activities.id"), nullable=False)
    email = Column(String, index=True, nullable=False)
    activity = relationship("Activity", back_populates="registrations")


def init_db_and_migrate(initial_activities: dict):
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    try:
        existing = session.query(Activity).count()
        if existing == 0:
            # seed DB from provided dict
            for name, data in initial_activities.items():
                act = Activity(name=name,
                               description=data.get("description", ""),
                               schedule=data.get("schedule", ""),
                               max_participants=data.get("max_participants", 0))
                session.add(act)
                session.flush()
                for email in data.get("participants", []):
                    reg = Registration(activity_id=act.id, email=email)
                    session.add(reg)
            session.commit()
    finally:
        session.close()


# Original in-memory activities used only to seed the database on first run
INITIAL_ACTIVITIES = {
    "Chess Club": {
        "description": "Learn strategies and compete in chess tournaments",
        "schedule": "Fridays, 3:30 PM - 5:00 PM",
        "max_participants": 12,
        "participants": ["michael@mergington.edu", "daniel@mergington.edu"]
    },
    "Programming Class": {
        "description": "Learn programming fundamentals and build software projects",
        "schedule": "Tuesdays and Thursdays, 3:30 PM - 4:30 PM",
        "max_participants": 20,
        "participants": ["emma@mergington.edu", "sophia@mergington.edu"]
    },
    "Gym Class": {
        "description": "Physical education and sports activities",
        "schedule": "Mondays, Wednesdays, Fridays, 2:00 PM - 3:00 PM",
        "max_participants": 30,
        "participants": ["john@mergington.edu", "olivia@mergington.edu"]
    },
    "Soccer Team": {
        "description": "Join the school soccer team and compete in matches",
        "schedule": "Tuesdays and Thursdays, 4:00 PM - 5:30 PM",
        "max_participants": 22,
        "participants": ["liam@mergington.edu", "noah@mergington.edu"]
    },
    "Basketball Team": {
        "description": "Practice and play basketball with the school team",
        "schedule": "Wednesdays and Fridays, 3:30 PM - 5:00 PM",
        "max_participants": 15,
        "participants": ["ava@mergington.edu", "mia@mergington.edu"]
    },
    "Art Club": {
        "description": "Explore your creativity through painting and drawing",
        "schedule": "Thursdays, 3:30 PM - 5:00 PM",
        "max_participants": 15,
        "participants": ["amelia@mergington.edu", "harper@mergington.edu"]
    },
    "Drama Club": {
        "description": "Act, direct, and produce plays and performances",
        "schedule": "Mondays and Wednesdays, 4:00 PM - 5:30 PM",
        "max_participants": 20,
        "participants": ["ella@mergington.edu", "scarlett@mergington.edu"]
    },
    "Math Club": {
        "description": "Solve challenging problems and participate in math competitions",
        "schedule": "Tuesdays, 3:30 PM - 4:30 PM",
        "max_participants": 10,
        "participants": ["james@mergington.edu", "benjamin@mergington.edu"]
    },
    "Debate Team": {
        "description": "Develop public speaking and argumentation skills",
        "schedule": "Fridays, 4:00 PM - 5:30 PM",
        "max_participants": 12,
        "participants": ["charlotte@mergington.edu", "henry@mergington.edu"]
    }
}


@app.on_event("startup")
def startup():
    init_db_and_migrate(INITIAL_ACTIVITIES)


def serialize_activity(act: Activity) -> dict:
    return {
        "description": act.description,
        "schedule": act.schedule,
        "max_participants": act.max_participants,
        "participants": [r.email for r in act.registrations]
    }


@app.get("/")
def root():
    return RedirectResponse(url="/static/index.html")


@app.get("/activities")
def get_activities():
    session = SessionLocal()
    try:
        acts = session.query(Activity).all()
        return {a.name: serialize_activity(a) for a in acts}
    finally:
        session.close()


@app.post("/activities/{activity_name}/signup")
def signup_for_activity(activity_name: str, email: str):
    session = SessionLocal()
    try:
        activity = session.query(Activity).filter_by(name=activity_name).first()
        if not activity:
            raise HTTPException(status_code=404, detail="Activity not found")

        # check already registered
        exists = session.query(Registration).filter_by(activity_id=activity.id, email=email).first()
        if exists:
            raise HTTPException(status_code=400, detail="Student is already signed up")

        # check max participants
        current = session.query(Registration).filter_by(activity_id=activity.id).count()
        if activity.max_participants and current >= activity.max_participants:
            raise HTTPException(status_code=400, detail="Activity is full")

        reg = Registration(activity_id=activity.id, email=email)
        session.add(reg)
        session.commit()
        return {"message": f"Signed up {email} for {activity_name}"}
    finally:
        session.close()


@app.delete("/activities/{activity_name}/unregister")
def unregister_from_activity(activity_name: str, email: str):
    session = SessionLocal()
    try:
        activity = session.query(Activity).filter_by(name=activity_name).first()
        if not activity:
            raise HTTPException(status_code=404, detail="Activity not found")

        reg = session.query(Registration).filter_by(activity_id=activity.id, email=email).first()
        if not reg:
            raise HTTPException(status_code=400, detail="Student is not signed up for this activity")

        session.delete(reg)
        session.commit()
        return {"message": f"Unregistered {email} from {activity_name}"}
    finally:
        session.close()
