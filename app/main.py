from fastapi import FastAPI

from app.api import donations, donors, recipients

app = FastAPI(title="Food Rescue Matcher")
app.include_router(donors.router)
app.include_router(recipients.router)
app.include_router(donations.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
