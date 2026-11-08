from fastapi import FastAPI

from app.api import (
    assessment,
    auth,
    courses,
    health,
    interaction,
    moderation,
    notifications,
    recommender,
    users,
)
from app.errors import install_error_handlers

app = FastAPI(title="CO3103 Group 6 API")
install_error_handlers(app)
app.include_router(health.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(users.router, prefix="/api")
app.include_router(recommender.router, prefix="/api")
app.include_router(courses.router, prefix="/api")
app.include_router(assessment.router, prefix="/api")
app.include_router(interaction.router, prefix="/api")
app.include_router(notifications.router, prefix="/api")
app.include_router(moderation.router, prefix="/api")
