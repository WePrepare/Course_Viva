"""Regression for what the deployment clearance found (WePrepare/Deployment_Analysis FINDINGS M5).

`semester` had no bounds: a huge value reached SQLite and overflowed its
INTEGER, `OverflowError` at library.py, a 500. Out of range is now refused
before it reaches the query.
"""

import pytest

ME = {"X-Candidate-Id": "c1ea0a00-0000-4000-8000-0000000000a4", "X-Role": "student"}


@pytest.mark.parametrize(
    "semester", ["99999999999999999999999", "9223372036854775808", "0", "-1", "13"]
)
def test_a_semester_out_of_range_is_refused(client, semester):
    response = client.get(
        "/v1/library/search", params={"q": "operating", "semester": semester}, headers=ME
    )
    assert response.status_code == 422, response.text


@pytest.mark.parametrize("semester", ["1", "4", "12"])
def test_a_real_semester_is_searched(client, semester):
    response = client.get(
        "/v1/library/search", params={"q": "operating", "semester": semester}, headers=ME
    )
    assert response.status_code == 200, response.text
