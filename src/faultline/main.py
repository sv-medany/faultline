from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from faultline.controllers import health_controller
from faultline.controllers.v1.router import router as v1_router
from faultline.core.app_services import AppServices
from faultline.core.settings import Settings
from faultline.middleware.auth import AuthMiddleware
from faultline.middleware.error_handlers import add_error_handlers
from faultline.repositories.caller_repository import CallerRepository
from faultline.repositories.unit_of_work import UnitOfWorkFactory
from faultline.services.auth_service import AccessKeyAuthenticator
from faultline.services.document_service import DocumentService
from faultline.services.member_service import MemberService
from faultline.storage.s3 import open_object_store


@asynccontextmanager
async def open_services(app: FastAPI) -> AsyncGenerator[None]:
    """The only place that decides which database, object store and kind of login are used."""
    settings = Settings()
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    sessions = async_sessionmaker(engine)
    try:
        async with open_object_store(settings) as store:
            unit_of_work = UnitOfWorkFactory(sessions)
            app.state.services = AppServices(
                authenticator=AccessKeyAuthenticator(CallerRepository(sessions)),
                members=MemberService(unit_of_work),
                documents=DocumentService(store, unit_of_work, settings.max_upload_bytes),
            )
            yield
    finally:
        await engine.dispose()


def create_app(services: AppServices | None = None) -> FastAPI:
    """Tests pass their own services. Without them, the app opens the real ones."""
    app = FastAPI(title="Faultline", lifespan=None if services else open_services)
    if services:
        app.state.services = services
    app.add_middleware(AuthMiddleware)
    add_error_handlers(app)
    app.include_router(health_controller.router)
    app.include_router(v1_router)
    return app
