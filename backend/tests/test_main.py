from fastapi import FastAPI

from app.main import create_app


def test_create_app_returns_fastapi_instance() -> None:
    # Factory builds a fresh app with the expected title
    application = create_app()
    assert isinstance(application, FastAPI)
    assert application.title == "Service Invoicing API"
