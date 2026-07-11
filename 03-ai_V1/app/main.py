from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import avatar, convert, demo, health, recognition, sign_plan, text


def create_app() -> FastAPI:
    app = FastAPI(
        title="Eshara AI Service",
        description="AI module for Arabic text/sign planning, avatar generation, and offline sign recognition.",
        version="0.1.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(text.router)
    app.include_router(sign_plan.router)
    app.include_router(avatar.router)
    app.include_router(convert.router)
    app.include_router(recognition.router)
    app.include_router(demo.router)

    return app


app = create_app()
