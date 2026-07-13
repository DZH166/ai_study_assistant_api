"""Provide a package-level development entry point for ``python -m app``."""

import uvicorn


def main() -> None:
    """Start the FastAPI application through the package entry point."""
    uvicorn.run("app.main:app", host="127.0.0.1", port=8001, reload=True)


if __name__ == "__main__":
    main()
