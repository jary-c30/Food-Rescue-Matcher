from fastapi import FastAPI

from app.api import donors

app = FastAPI(title="Food Rescue Matcher")
app.include_router(donors.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
