from fastapi import FastAPI
from app.api.router import router
from app.core.config import settings



app = FastAPI(
    title=settings.APP_NAME,
    description="Full Stack Task Manager API",
    version="1.0.0",
    debug=settings.DEBUG,
)


app.include_router(
    router,
    prefix=settings.API_V1_PREFIX,
)


@app.get('/', tags=["Root"])
async def root():
    return {
        "application": settings.APP_NAME,
        "status": "running",
        "docs": "/docs",
    }
