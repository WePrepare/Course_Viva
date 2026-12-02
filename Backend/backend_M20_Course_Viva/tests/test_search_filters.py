"""FR-20.9's campus filter, 2026-12-02: search by campus as well as branch and
semester. CSE runs at both test campuses, Aerospace at Coimbatore only."""

from __future__ import annotations

from backend_M20_Course_Viva import library, materials

from .test_library import BOB, CSE_OS, NOTES, OWN, _docx

AE_MECH = "btech-ae-2019:19AEE101"


def _both(session):
    materials.add_file(
        session, course_id=CSE_OS, data=NOTES, filename="os.docx", added_by="alice", permission=OWN
    )
    materials.add_file(
        session,
        course_id=AE_MECH,
        data=_docx("Belady's anomaly, explained for an aerospace class."),
        filename="ae.docx",
        added_by="alice",
        permission=OWN,
    )


def test_a_campus_keeps_only_the_branches_it_runs(session):
    _both(session)
    everywhere = library.search(session, "Belady", BOB)["pages"]
    assert {p["course_id"] for p in everywhere} == {CSE_OS, AE_MECH}

    at_amritapuri = library.search(session, "Belady", BOB, campus_id="amritapuri")["pages"]
    assert [p["course_id"] for p in at_amritapuri] == [CSE_OS]
    at_coimbatore = library.search(session, "Belady", BOB, campus_id="coimbatore")["pages"]
    assert {p["course_id"] for p in at_coimbatore} == {CSE_OS, AE_MECH}


def test_the_campus_filter_applies_to_courses_too(session):
    found = library.search(session, "Engineering Mechanics", BOB, campus_id="amritapuri")
    assert found["courses"] == []
    found = library.search(session, "Engineering Mechanics", BOB, campus_id="coimbatore")
    assert [c["code"] for c in found["courses"]] == ["19AEE101"]


def test_filters_combine(session):
    _both(session)
    found = library.search(
        session, "Belady", BOB, campus_id="coimbatore", programme_id="btech-ae", semester=1
    )
    assert [p["course_id"] for p in found["pages"]] == [AE_MECH]


def test_the_api_takes_the_campus(client):
    body = client.get(
        "/v1/library/search", params={"q": "operating", "campus": "amritapuri"}
    ).json()
    assert [c["code"] for c in body["courses"]] == ["23CSE201"]
    body = client.get(
        "/v1/library/search", params={"q": "mechanics", "campus": "amritapuri"}
    ).json()
    assert body["courses"] == []


def test_a_search_can_stay_inside_one_course(session):
    _both(session)
    found = library.search(session, "Belady", BOB, course_id=AE_MECH)
    assert [p["course_id"] for p in found["pages"]] == [AE_MECH]
    assert all(c["id"] == AE_MECH for c in found["courses"])
