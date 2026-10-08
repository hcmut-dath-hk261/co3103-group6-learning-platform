"""Mọi lỗi API trả về cùng một dạng, xem mục Errors trong docs/api-conventions.md."""

from http import HTTPStatus

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class ApiError(HTTPException):
    """Lỗi có mã máy đọc được. Frontend rẽ nhánh theo code, không theo message."""

    def __init__(
        self, status_code: int, code: str, message: str, headers: dict[str, str] | None = None
    ) -> None:
        super().__init__(status_code=status_code, detail=message, headers=headers)
        self.code = code


def _body(code: str, message: str, fields: list[dict[str, str]] | None = None) -> dict:
    error: dict = {"code": code, "message": message}
    if fields is not None:
        error["fields"] = fields
    return {"error": error}


async def _http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    # Lỗi do FastAPI tự sinh (sai đường dẫn, sai method) không có code, lấy theo mã HTTP.
    code = getattr(exc, "code", HTTPStatus(exc.status_code).phrase.lower().replace(" ", "_"))
    return JSONResponse(
        _body(code, str(exc.detail)), status_code=exc.status_code, headers=exc.headers
    )


async def _validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    fields = [
        {"field": ".".join(str(part) for part in err["loc"]), "message": err["msg"]}
        for err in exc.errors()
    ]
    return JSONResponse(
        _body("validation_error", "Request validation failed", fields), status_code=422
    )


async def _unhandled_error(request: Request, exc: Exception) -> JSONResponse:
    # Chi tiết lỗi chỉ nằm trong log của server, không trả cho người gọi.
    return JSONResponse(_body("internal_error", "Internal server error"), status_code=500)


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(Exception, _unhandled_error)
