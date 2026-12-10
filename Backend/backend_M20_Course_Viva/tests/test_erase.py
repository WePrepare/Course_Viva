"""Erasing a student (2026-12-10): Settings' "Delete everything" reaches M20.

It called only M04, and every viva stayed here with the student's answers, and so did what they
uploaded. These pin what goes (vivas, turns, private material and its file), what stays (material
shared with everyone, without the uploader's name; another student's viva), and who may ask.
"""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

from backend_M20_Course_Viva import llm, storage
from backend_M20_Course_Viva.models import Material, Viva, VivaTurn

from .conftest import as_curator, as_student
from .stubs import StubLLM, deck
from .test_viva import ME, SOMEONE_ELSE, _say, _start, _upload

STUDENT = ME["X-Candidate-Id"]


@pytest.fixture
def model():
    stub = StubLLM()
    llm.set_llm(stub)
    yield stub
    llm.set_llm(None)


def _vivas(engine, who: str) -> tuple[int, int]:
    with Session(engine) as s:
        vivas = s.exec(select(Viva).where(Viva.student == who)).all()
        turns = s.exec(select(VivaTurn).where(VivaTurn.viva_id.in_([v.id for v in vivas]))).all()
    return len(vivas), len(turns)


def test_a_student_erases_vivas_answers_and_private_material(client, engine, model):
    private = _upload(client)
    shared = _upload(
        client, data=deck(["Shared slide about joins"]), name="shared.pptx", visibility="platform"
    )
    # A student's "share with everyone" waits for the placement cell; approved, it is everyone's.
    approved = client.post(f"/v1/library/materials/{shared['id']}/approve", headers=as_curator())
    assert approved.status_code == 200, approved.text
    started = _start(client)
    assert started.status_code == 201, started.text
    viva = started.json()
    _say(client, viva["viva"]["id"] if "viva" in viva else viva["id"], "Four conditions.")
    # Their own private copy of the same file: one file on disk, two rows.
    _upload(client, headers=SOMEONE_ELSE)
    assert _start(client, headers=SOMEONE_ELSE).status_code == 201
    with Session(engine) as s:
        digest = s.get(Material, private["id"]).sha256
        filename = s.get(Material, private["id"]).filename
    assert storage.path_for(digest, filename).exists()

    response = client.delete(f"/v1/vivas/candidate/{STUDENT}", headers=ME)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["module"] == "M20"
    assert _vivas(engine, STUDENT) == (0, 0)
    assert _vivas(engine, SOMEONE_ELSE["X-Candidate-Id"])[0] == 1, "another student's viva went"
    with Session(engine) as s:
        assert s.get(Material, private["id"]) is None
        kept = s.get(Material, shared["id"])
        assert kept is not None, "shared material went with its uploader"
        assert kept.added_by != STUDENT, "shared material still names who added it"
    assert storage.path_for(digest, filename).exists(), "a file another student uses went"


def test_a_private_file_only_this_student_used_goes(client, engine, model):
    private = _upload(client)
    with Session(engine) as s:
        digest = s.get(Material, private["id"]).sha256
        filename = s.get(Material, private["id"]).filename
    assert storage.path_for(digest, filename).exists()
    assert client.delete(f"/v1/vivas/candidate/{STUDENT}", headers=ME).status_code == 200
    assert not storage.path_for(digest, filename).exists(), "the private file survived"


def test_nobody_else_may_erase_a_student(client, engine, model):
    _upload(client)
    assert _start(client).status_code == 201
    assert client.delete(f"/v1/vivas/candidate/{STUDENT}", headers=SOMEONE_ELSE).status_code == 403
    officer = {"X-Candidate-Id": "po-1", "X-Role": "placement_officer"}
    assert client.delete(f"/v1/vivas/candidate/{STUDENT}", headers=officer).status_code == 403
    assert _vivas(engine, STUDENT)[0] == 1


def test_erasing_a_student_with_nothing_here_is_not_an_error(client):
    who = "student-nobody"
    response = client.delete(f"/v1/vivas/candidate/{who}", headers=as_student(who))
    assert response.status_code == 200
    assert response.json()["deleted"] == {}
