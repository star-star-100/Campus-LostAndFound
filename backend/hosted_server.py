from os import environ

import uvicorn

from app.config import Settings
from app.seed import prepare_database


def main():
    settings = Settings.load()
    if settings.database_url.get_backend_name() == "sqlite":
        prepare_database(settings)
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=int(environ.get("PORT", "8000")),
        proxy_headers=True,
        ws="websockets-sansio",
    )


if __name__ == "__main__":
    main()
