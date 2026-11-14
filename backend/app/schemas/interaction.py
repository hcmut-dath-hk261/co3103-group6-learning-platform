from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints, field_validator


def _non_blank_body(value: str) -> str:
    if not value.strip():
        raise ValueError("body must not be blank")
    return value


class ThreadCreate(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    body: str = Field(min_length=1)

    _check_body = field_validator("body")(_non_blank_body)


class ThreadOut(BaseModel):
    id: int
    lesson_id: int
    author_id: int
    author_name: str
    title: str
    body: str
    is_hidden: bool
    created_at: datetime
    updated_at: datetime


class PostCreate(BaseModel):
    body: str = Field(min_length=1)

    _check_body = field_validator("body")(_non_blank_body)


class PostOut(BaseModel):
    id: int
    thread_id: int
    author_id: int
    author_name: str
    body: str
    is_hidden: bool
    created_at: datetime
    updated_at: datetime
