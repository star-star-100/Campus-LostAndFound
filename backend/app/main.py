from fastapi import FastAPI

app = FastAPI(title="Campus Lost and Found", version="0.1.0")


@app.get("/api/health")
def health():
    """Liveness only; database integration is not implemented yet."""
    return {"status": "ok", "database": "not_configured"}
