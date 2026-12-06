import base64

import pytest

from tests.conftest import make_client

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
BASE = "/api/v1/academy"


def test_seed_content_present_and_idempotent(alice):
    cs = alice.get(f"{BASE}/courses").json()
    assert len(cs) >= 15
    from app.database import SessionLocal
    from app.services import academy_service
    with SessionLocal() as db:
        assert academy_service.seed(db) == 0
    assert len(alice.get(f"{BASE}/courses").json()) == len(cs)


def test_lesson_has_ten_part_content_and_hides_answers(alice):
    c = alice.get(f"{BASE}/courses").json()[0]
    d = alice.get(f"{BASE}/courses/{c['slug']}").json()
    slug = d["modules"][0]["lessons"][0]["slug"]
    ls = alice.get(f"{BASE}/lessons/{slug}").json()
    for k in ("what", "why", "how", "simple", "example", "mistakes", "risks", "exercise"):
        assert ls["content"][k]
    assert ls["quiz"] and all("correct_index" not in q for q in ls["quiz"]["questions"])


def _first_quiz_lesson(c):
    d = c.get(f"{BASE}/courses").json()
    for course in d:
        det = c.get(f"{BASE}/courses/{course['slug']}").json()
        for m in det["modules"]:
            for ls in m["lessons"]:
                if ls["has_quiz"]:
                    return course["slug"], ls["slug"]
    raise AssertionError


def test_quiz_graded_server_side(alice):
    _, slug = _first_quiz_lesson(alice)
    ls = alice.get(f"{BASE}/lessons/{slug}").json()
    n = len(ls["quiz"]["questions"])
    r = alice.post(f"{BASE}/lessons/{slug}/quiz", json={"answers": [None] * n}).json()
    assert r["score_percent"] == 0 and not r["passed"]
    assert all("correct_index" in x for x in r["results"])
    perfect = [x["correct_index"] for x in r["results"]]
    r2 = alice.post(f"{BASE}/lessons/{slug}/quiz", json={"answers": perfect}).json()
    assert r2["score_percent"] == 100 and r2["passed"]
    assert alice.post(f"{BASE}/lessons/{slug}/quiz", json={"answers": [0]}).status_code == 422 or n == 1
    assert alice.post(f"{BASE}/lessons/{slug}/quiz", json={"answers": [99] * n}).status_code == 422


def test_progress_resume_save_and_isolation(client):
    a, b = make_client("pa@example.com"), make_client("pb@example.com")
    cs = a.get(f"{BASE}/courses").json()
    slug = cs[0]["slug"]
    lesson = a.get(f"{BASE}/courses/{slug}").json()["modules"][0]["lessons"][0]["slug"]
    a.get(f"{BASE}/lessons/{lesson}")
    dash = a.get(f"{BASE}/dashboard").json()
    assert dash["recommended"]["slug"] == lesson  # resume
    assert a.put(f"{BASE}/lessons/{lesson}/complete", json={"completed": True}).status_code == 200
    det = a.get(f"{BASE}/courses/{slug}").json()
    assert det["n_completed"] == 1 and det["enrolled"] and det["progress_percent"] > 0
    assert a.put(f"{BASE}/lessons/{lesson}/save", json={"completed": True}).json()["saved"] is True
    assert [s["slug"] for s in a.get(f"{BASE}/saved").json()] == [lesson]
    # user b sees none of it
    assert b.get(f"{BASE}/courses/{slug}").json()["n_completed"] == 0
    assert b.get(f"{BASE}/saved").json() == []
    assert b.get(f"{BASE}/history").json() == []
    assert any(e["type"] == "lesson_completed" for e in a.get(f"{BASE}/history").json())


def test_certificate_rule(client, admin):
    # small custom course so the rule is exercised end to end
    cid = admin.post(f"{BASE}/admin/courses", json={"slug": "cert-test", "title": "Cert test", "category": "investing", "is_published": True}).json()["id"]
    mid = admin.post(f"{BASE}/admin/courses/{cid}/modules", json={"title": "M"}).json()["id"]
    content = {"what": "w", "why": "y", "how": "h", "simple": "s", "example": "e", "exercise": "x"}
    lid = admin.post(f"{BASE}/admin/modules/{mid}/lessons", json={"slug": "cert-lesson", "title": "L", "is_published": True, "content": content}).json()["id"]
    admin.put(f"{BASE}/admin/lessons/{lid}/quiz", json={"questions": [{"text": "2+2?", "options": ["3", "4"], "correct_index": 1}]})
    u = make_client("cert@example.com")
    u.put(f"{BASE}/lessons/cert-lesson/complete", json={"completed": True})
    assert u.get(f"{BASE}/certificates").json() == []  # quiz not attempted
    assert u.post(f"{BASE}/lessons/cert-lesson/quiz", json={"answers": [0]}).json()["certificate_code"] is None  # failed
    assert u.get(f"{BASE}/certificates").json() == []
    code = u.post(f"{BASE}/lessons/cert-lesson/quiz", json={"answers": [1]}).json()["certificate_code"]
    assert code and u.get(f"{BASE}/certificates/{code}").json()["course_slug"] == "cert-test"
    assert make_client("cert2@example.com").get(f"{BASE}/certificates/{code}").status_code == 404


def test_admin_only_and_unpublished_hidden(alice, admin):
    assert alice.get(f"{BASE}/admin/courses").status_code == 403
    assert alice.post(f"{BASE}/admin/courses", json={"slug": "nope", "title": "x", "category": "investing"}).status_code == 403
    assert alice.get("/api/v1/auth/me").json()["is_admin"] is False and admin.get("/api/v1/auth/me").json()["is_admin"] is True
    r = admin.post(f"{BASE}/admin/courses", json={"slug": "draft-course", "title": "Draft", "category": "forex"})
    assert r.status_code == 201
    assert "draft-course" not in [c["slug"] for c in alice.get(f"{BASE}/courses").json()]
    assert alice.get(f"{BASE}/courses/draft-course").status_code == 404
    assert admin.post(f"{BASE}/admin/courses", json={"slug": "draft-course", "title": "Dup", "category": "forex"}).status_code == 409
    assert admin.post(f"{BASE}/admin/courses", json={"slug": "Bad Slug", "title": "x", "category": "forex"}).status_code == 422


def test_resources_and_image_validation(alice, admin):
    slug = alice.get(f"{BASE}/courses").json()[0]["slug"]
    lid = admin.get(f"{BASE}/admin/courses").json()[0]["modules"][0]["lessons"][0]["id"]
    assert admin.post(f"{BASE}/admin/lessons/{lid}/resources", json={"kind": "video", "title": "v", "url": "javascript:alert(1)"}).status_code == 422
    assert admin.post(f"{BASE}/admin/lessons/{lid}/resources", json={"kind": "video", "title": "v", "url": "https://example.com/v"}).status_code == 201
    svg = b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>"
    assert admin.post(f"{BASE}/admin/lessons/{lid}/images", files={"file": ("a.svg", svg, "image/svg+xml")}).status_code == 422
    assert admin.post(f"{BASE}/admin/lessons/{lid}/images", files={"file": ("a.png", b"not a png", "image/png")}).status_code == 422
    assert admin.post(f"{BASE}/admin/lessons/{lid}/images", files={"file": ("a.png", PNG + b"0" * 1_100_000, "image/png")}).status_code == 422
    assert alice.post(f"{BASE}/admin/lessons/{lid}/images", files={"file": ("a.png", PNG, "image/png")}).status_code == 403
    r = admin.post(f"{BASE}/admin/lessons/{lid}/images", files={"file": ("a.png", PNG, "image/png")}, data={"title": "pic"})
    assert r.status_code == 201
    f = alice.get(f"{BASE}/resources/{r.json()['id']}/file")
    assert f.status_code == 200 and f.headers["content-type"] == "image/png" and f.content == PNG


def test_requires_login(client):
    from fastapi.testclient import TestClient
    from app.main import app
    assert TestClient(app).get(f"{BASE}/courses").status_code == 401
