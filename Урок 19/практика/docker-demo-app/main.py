from fastapi import FastAPI, Request, Depends
from sqlalchemy.orm import Session
import os

from database import SessionLocal, init_db, VisitLog

app = FastAPI(title=os.getenv("APP_TITLE", "Default Title"))


@app.on_event("startup")
def startup_event():
    init_db()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/")
def read_root(request: Request, db: Session = Depends(get_db)):
    client_ip = request.client.host if request.client else "unknown"
    db_visit = VisitLog(client_ip=client_ip)
    db.add(db_visit)
    db.commit()
    db.refresh(db_visit)

    total_visits = db.query(VisitLog).count()

    return {
        "message": "Hello from Dockerized FastAPI with PostgreSQL!",
        "environment": os.getenv("ENVIRONMENT", "development"),
        "total_visits": total_visits,
        "your_ip": client_ip
    }


@app.get("/logs")
def read_logs(db: Session = Depends(get_db)):
    logs = db.query(VisitLog).all()
    return [
        {
            "id": log.id,
            "client_ip": log.client_ip,
            "visited_at": log.visited_at
        }
        for log in logs
    ]
