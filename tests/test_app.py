"""The desk and its web address."""
import sqlite3

import pytest
from fastapi.testclient import TestClient

from app import main


@pytest.fixture
def web(desk, monkeypatch):
    monkeypatch.setattr(main, "desk", desk)
    return TestClient(main.app, base_url="http://localhost")


def first(web, status):
    return next(a for a in web.get("/api/applicants").json() if a["status"] == status)


def test_every_applicant_opens_and_the_offer_is_inside_the_limits(web):
    people = web.get("/api/applicants").json()
    assert len(people) == 24 and {a["status"] for a in people} == {"check", "full", "smaller", "decline"}
    for a in people:
        d = web.get(f"/api/applicants/{a['id']}").json()
        assert d["first"]["fits"] or a["status"] in ("check", "decline")
        assert all(c["loan"] > a["offer"] for c in d["changes"])


def test_the_slider_gives_the_same_answer_as_the_offer(web):
    a = first(web, "smaller")
    t = web.get(f"/api/applicants/{a['id']}/try", params={"loan": a["offer"], "shaped": a["shaped"]}).json()
    assert t["fits"] and t == web.get(f"/api/applicants/{a['id']}").json()["first"]


def test_rules_are_enforced_by_the_server(web):
    no, check, full = first(web, "decline"), first(web, "check"), first(web, "full")
    send = lambda a, **b: web.post(f"/api/applicants/{a['id']}/decision", json=b)
    assert "Write why" in send(no, decision="lend", loan=no["asked"]).json()["detail"]
    assert "Write what you checked" in send(check, decision="lend", loan=50_000).json()["detail"]
    assert "Write why you are saying no" in send(full, decision="decline").json()["detail"]
    assert send(full, decision="lend", loan=full["asked"] + 5000).status_code == 409
    assert send(full, decision="lend", loan=0).status_code == 422 and send(full, decision="maybe").status_code == 422
    assert send(full, decision="lend", loan=full["offer"], shaped=full["shaped"]).status_code == 201
    assert send(full, decision="decline", note="I changed my mind").status_code == 409


def test_the_future_stays_hidden_until_a_decision(web):
    a = first(web, "full")
    assert web.get(f"/api/applicants/{a['id']}/next-year").status_code == 409
    web.post(f"/api/applicants/{a['id']}/decision", json={"decision": "lend", "loan": a["offer"], "shaped": a["shaped"]})
    y = web.get(f"/api/applicants/{a['id']}/next-year").json()
    assert len(y["cash"]) == 12 and y["lent"] and sum(y["paid"]) <= sum(y["due"]) + 12


def test_a_rejection_letter_gives_reasons_but_no_scores(web):
    for a in web.get("/api/applicants").json():
        if a["status"] == "decline":
            text = web.post(f"/api/applicants/{a['id']}/decision", json={"decision": "decline"}).json()["letter"]
            assert "The main reasons are:\n- " in text and "a person will check them" in text
            assert "risk of default" not in text and "scorecard" not in text


@pytest.mark.parametrize("path,code", [("/api/applicants/99", 404), ("/api/applicants/abc", 422), ("/api/applicants/1/try?loan=5", 422), ("/api/applicants/1/try?loan=nan", 422), ("/api/applicants/1/proof/secret", 422), ("/api/applicants/0", 404), ("/api/nothing", 404)])
def test_bad_requests_are_refused(web, path, code):
    assert web.get(path).status_code == code


def test_proof_matches_the_claim(web):
    a = next(a for a in web.get("/api/applicants").json() if a["status"] == "check" and any("circles" in c or "same party" in c for c in web.get(f"/api/applicants/{a['id']}").json()["check"]))
    claim = web.get(f"/api/applicants/{a['id']}").json()["check"][0]
    assert claim.startswith(f"{len(web.get(f'/api/applicants/{a['id']}/proof/circular').json())} times")


def test_the_log_only_grows(desk):
    desk.decide(1, "lend", 50_000, False, "Testing the log here")
    for change in ("DELETE FROM log", "UPDATE log SET what = 'nothing'"):
        with pytest.raises(sqlite3.IntegrityError):
            desk.db.execute(change)
    desk.db.rollback()
    assert len(desk.history()) == 1
    desk.restart()
    assert desk.history() == [] and desk.decision(1) is None


def test_only_this_computer(web):
    assert web.get("/api/log", headers={"Host": "evil.example"}).status_code == 400
    assert web.post("/api/applicants/1/decision", content="decision=decline", headers={"Content-Type": "text/plain"}).status_code == 422
    assert "default-src 'self'" in web.get("/").headers["content-security-policy"]
