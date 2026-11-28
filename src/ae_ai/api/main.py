"""Ponto de entrada da API REST e do dashboard."""

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import InterfaceError, OperationalError, SQLAlchemyError

from ae_ai import __version__
from ae_ai.api.routes.academic import router
from ae_ai.api.routes.analytics import router as analytics_router
from ae_ai.database.config import DatabaseConfigurationError
from ae_ai.services.students import StudentConflict, StudentNotFound

FRONTEND_DIRECTORY = Path(__file__).resolve().parents[3] / "frontend"


def create_app(frontend: Path = FRONTEND_DIRECTORY) -> FastAPI:
    app = FastAPI(
        title="AE-AI",
        version=__version__,
        description="API local de análise de desempenho acadêmico.",
    )
    app.include_router(router, prefix="/api/v1")
    app.include_router(analytics_router, prefix="/api/v1")
    app.mount("/static", StaticFiles(directory=frontend, check_dir=False), name="static")

    @app.get("/", include_in_schema=False)
    def dashboard():
        page = frontend / "index.html"
        if not page.is_file():
            raise HTTPException(503, "Arquivos do dashboard indisponíveis.")
        return FileResponse(page, media_type="text/html")

    @app.exception_handler(StudentNotFound)
    def missing_student(_request: Request, error: StudentNotFound):
        return JSONResponse(status_code=404, content={"detail": str(error)})

    @app.exception_handler(StudentConflict)
    def conflicting_student(_request: Request, error: StudentConflict):
        return JSONResponse(status_code=409, content={"detail": str(error)})

    @app.exception_handler(DatabaseConfigurationError)
    @app.exception_handler(InterfaceError)
    @app.exception_handler(OperationalError)
    def unavailable_database(_request: Request, _error: Exception):
        return JSONResponse(status_code=503, content={"detail": "Banco de dados indisponível."})

    @app.exception_handler(SQLAlchemyError)
    def database_error(_request: Request, _error: SQLAlchemyError):
        return JSONResponse(status_code=500, content={"detail": "Falha na operação com o banco de dados."})

    @app.exception_handler(RequestValidationError)
    def invalid_request(_request: Request, error: RequestValidationError):
        details = [
            {field: entry[field] for field in ("loc", "msg", "type")}
            for entry in error.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": details})

    return app


app = create_app()
