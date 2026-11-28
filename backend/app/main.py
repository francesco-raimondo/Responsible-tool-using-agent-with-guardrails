from fastapi import APIRouter, FastAPI
 
app = FastAPI(
    title="API",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

@app.get("/health")
def health():
    return {"status": "ok"}
 