from fastapi import FastAPI

from app.api import health

app = FastAPI(title="CO3103 Group 6 API")
app.include_router(health.router, prefix="/api")
