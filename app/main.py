"""Lehar's screen and the actions behind it. Runs on your own computer, on made-up businesses."""
import json
import os
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field

from app.desk import Desk, NotAllowed

ROOT = Path(__file__).resolve().parent.parent
desk = Desk(os.environ.get("LEHAR_DB", ROOT / "data" / "desk.db"))
app = FastAPI(title="Lehar", description="Small-business loans on made-up data.", docs_url=None, redoc_url=None, max_body_size=10_000)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=os.environ.get("LEHAR_HOSTS", "localhost,127.0.0.1").split(","))
api = APIRouter(prefix="/api")


@app.middleware("http")
async def safety_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"
    return response


def known(applicant: int) -> int:
    if applicant not in desk.people.index:
        raise HTTPException(404, "There is no applicant with this number.")
    return applicant


Known = Annotated[int, Depends(known)]
Loan = Annotated[float, Field(ge=10_000, le=10_000_000)]


class Decision(BaseModel):
    decision: Literal["lend", "decline"]
    loan: Annotated[float, Field(ge=0, le=10_000_000)] = 0
    shaped: bool = False
    note: Annotated[str, Field(max_length=500)] = ""


@api.get("/applicants")
def applicants() -> list[dict]:
    return desk.listed()


@api.get("/applicants/{applicant}")
def applicant(applicant: Known) -> dict:
    return desk.full(applicant)


@api.get("/applicants/{applicant}/try")
def try_loan(applicant: Known, loan: Loan, shaped: bool = False) -> dict:
    return desk.tried(applicant, loan, shaped)


@api.get("/applicants/{applicant}/proof/{measure}")
def proof(applicant: Known, measure: Literal["circular", "returns_12m", "buyer_share"]) -> list[dict]:
    return desk.proof(applicant, measure)


@api.post("/applicants/{applicant}/decision", status_code=201)
def decide(applicant: Known, body: Decision) -> dict:
    if body.decision == "lend" and body.loan < 10_000:
        raise HTTPException(422, "Choose a loan of at least ₹10,000.")
    try:
        desk.decide(applicant, body.decision, body.loan, body.shaped, body.note)
    except NotAllowed as no:
        raise HTTPException(409, str(no)) from None
    return desk.full(applicant)


@api.get("/applicants/{applicant}/next-year")
def next_year(applicant: Known, late: Annotated[int, Field(ge=0, le=3)] = 0) -> dict:
    try:
        return desk.next_year(applicant, late)
    except NotAllowed as no:
        raise HTTPException(409, str(no)) from None


@api.get("/log")
def log() -> list[dict]:
    return [r | {"name": desk.people["name"][r["applicant"]]} for r in desk.history()]


@api.get("/results")
def results() -> dict:
    read = lambda name: json.loads((ROOT / "results" / name).read_text("utf-8"))
    return {"main": read("main.json"), "repeats": [{k: r[k] for k in ("test", "bad_year", "late_year", "same_loan", "late_season")} for r in read("repeats.json")]}


@api.post("/restart")
def restart() -> dict:
    desk.restart()
    return {"restarted": True}


@app.get("/health")
def health() -> dict:
    return {"ok": True}


app.include_router(api)
app.frontend("/", directory=str(ROOT / "web"))
