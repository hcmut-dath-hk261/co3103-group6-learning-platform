from fastapi import FastAPI

from app.api import health, users
from app.errors import install_error_handlers

app = FastAPI(title="CO3103 Group 6 API")
install_error_handlers(app)
app.include_router(health.router, prefix="/api")
app.include_router(users.router, prefix="/api")
