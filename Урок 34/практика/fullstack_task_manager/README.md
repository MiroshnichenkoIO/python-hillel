# Full stack application for task management.


## Technologies

### Backend
- Python
- FastAPI
- SQLModel
- Pydantic Settings

## Run

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-lock.txt
copy backend\.env.example backend\.env
python -m uvicorn app.main:app --reload --app-dir backend
```

API docs: http://127.0.0.1:8000/docs
