"""Run the isolated Auth & Smart Notifications FastAPI server locally."""

import uvicorn

from src.shared.config import get_settings


def main() -> None:
    settings = get_settings()
    print(f"Starting Auth & Notifications server at http://{settings.HOST}:{settings.PORT}")
    uvicorn.run(
        "src.app:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=False,
        log_level="info",
    )


if __name__ == "__main__":
    main()
