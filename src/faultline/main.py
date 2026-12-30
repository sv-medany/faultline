from fastapi import FastAPI

from faultline.controllers import health_controller


def create_app() -> FastAPI:
    app = FastAPI(title="Faultline")
    app.include_router(health_controller.router)
    return app
