"""End-to-end HTTP contracts on an isolated database with two independent users."""

from fastapi.testclient import TestClient
from main import app
from study import Card, StudyPack
import study


def test_private_study_lifecycle(authenticated_client, monkeypatch):
    a = authenticated_client
    b = TestClient(app)
    other = b.post(
        "/api/register",
        json={
            "username": "other-student",
            "email": "other@example.org",
            "password": "test-pass-4477",
        },
    )
    assert other.status_code == 200
    text = "A stack follows last in first out. Push adds an element to the top."

    def capture(client):
        return client.post(
            "/api/study/sources",
            files={"file": ("stack.txt", text, "text/plain")},
            data={"subject": "Algorithms"},
        )

    src = capture(a).json()
    path = "/api/study/sources/" + str(src["id"])
    assert capture(a).json()["id"] == src["id"]
    assert b.get("/api/study/sources").json() == []
    change = {"revision": 1, "title": "Stacks", "pages": [text]}
    assert b.get(path).status_code == 404
    assert b.get(path + "/file").status_code == 404
    assert b.put(path, json=change).status_code == 404
    assert b.delete(path, params={"revision": 1}).status_code == 404
    assert b.get("/api/users/1").status_code == 403
    assert (
        b.post(
            "/api/materials/import",
            data={"user_id": "1", "subject": "private"},
            files={"file": ("n.txt", text)},
        ).status_code
        == 403
    )
    assert b.get("/api/materials/1").status_code == 403
    assert a.get(path + "/file").content == text.encode()
    assert a.put(path, json=change).status_code == 200
    assert a.put(path, json=change).status_code == 409
    assert (
        a.post(
            "/api/study/ask", json={"subject": "Algorithms", "query": "photosynthesis"}
        ).json()["citation"]
        is None
    )

    async def fixture_result(schema, prompt):
        assert "last in first out" in prompt
        return StudyPack(
            summary="Stacks store items in LIFO order.",
            cards=[
                Card(
                    topic="stack",
                    question="Which item is removed first?",
                    options=["Newest", "Oldest", "Random"],
                    correct=0,
                    explanation="Read the LIFO sentence again.",
                    quote="last in first out",
                    page=1,
                )
            ],
        )

    monkeypatch.setattr(study, "structured", fixture_result)
    pack = a.post(path + "/pack", params={"revision": 2}).json()
    assert "correct" not in pack["cards"][0]
    ans = {"revision": pack["revision"], "card": 0, "choice": 1}
    result = a.post(path + "/answers", json=ans).json()
    assert not result["attempts"][0]["correct"] and result["due"]
    assert a.post(path + "/answers", json=ans).status_code == 409
    assert b.post("/api/study/attempts/1/rating?useful=true").status_code == 404
    assert a.post("/api/study/attempts/1/rating?useful=true").status_code == 200
    assert b.get(path + "/file").status_code == 404
    assert a.delete(path, params={"revision": result["revision"]}).status_code == 200
    assert a.get(path).status_code == 404
    assert b.post("/api/logout").status_code == 200
    assert b.get("/api/study/sources").status_code == 401


def test_questions_require_a_confirmed_page_and_an_exact_quote(
    authenticated_client, monkeypatch
):
    client = authenticated_client
    book = "A stack removes the most recently added item first."
    upload = client.post(
        "/api/study/sources",
        data={"subject": "Structures"},
        files={"file": ("stack.txt", book, "text/plain")},
    )
    assert upload.status_code == 200
    source = upload.json()
    query = {"subject": "Structures", "query": "stack"}
    assert client.post("/api/study/ask", json=query).json()["citation"] is None

    edited = client.put(
        f"/api/study/sources/{source['id']}",
        json={"revision": source["revision"], "pages": [book], "title": "Stacks"},
    )
    assert edited.status_code == 200
    answers = iter(
        [
            study.EvidenceAnswer(
                answer="Newest first", reference=1, quote="most recently added"
            ),
            study.EvidenceAnswer(
                answer="Unsupported", reference=1, quote="oldest element first"
            ),
            study.EvidenceAnswer(answer="Insufficient evidence", reference=0, quote=""),
        ]
    )

    async def respond(schema, prompt):
        assert schema is study.EvidenceAnswer and book in prompt
        return next(answers)

    monkeypatch.setattr(study, "structured", respond)
    valid = client.post("/api/study/ask", json=query)
    assert valid.status_code == 200
    assert valid.json()["citation"] == {
        "source": source["id"],
        "title": "Stacks",
        "page": 1,
        "quote": "most recently added",
    }
    assert client.post("/api/study/ask", json=query).status_code == 502
    assert client.post("/api/study/ask", json=query).json()["citation"] is None
