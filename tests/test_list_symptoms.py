"""GET /api/patients/{patient_id}/symptoms - sorting, isolation and validation."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from tests.helpers import assert_validation_error, post_symptom

BASE = datetime(2026, 1, 10, 8, 0, tzinfo=UTC)


def history(client: TestClient, patient_id: str = "p1", **params: str):
    return client.get(f"/api/patients/{patient_id}/symptoms", params=params)


def seed_out_of_order(client: TestClient, patient_id: str = "p1") -> None:
    """Insert entries deliberately not in chronological order."""
    for day, name in [(3, "third"), (1, "first"), (4, "fourth"), (2, "second")]:
        response = post_symptom(
            client,
            patient_id=patient_id,
            symptom=name,
            timestamp=(BASE + timedelta(days=day)).isoformat(),
        )
        assert response.status_code == 201


def test_entries_are_returned_in_ascending_order_by_default(client: TestClient) -> None:
    seed_out_of_order(client)

    response = history(client)

    assert response.status_code == 200
    body = response.json()
    assert body["patient_id"] == "p1"
    assert body["count"] == 4
    assert [item["symptom"] for item in body["items"]] == ["first", "second", "third", "fourth"]


def test_order_desc_returns_newest_first(client: TestClient) -> None:
    seed_out_of_order(client)

    response = history(client, order="desc")

    assert response.status_code == 200
    assert [i["symptom"] for i in response.json()["items"]] == [
        "fourth",
        "third",
        "second",
        "first",
    ]


def test_order_asc_explicit_matches_default(client: TestClient) -> None:
    seed_out_of_order(client)
    assert history(client, order="asc").json() == history(client).json()


def test_sorting_uses_instant_not_local_clock_time(client: TestClient) -> None:
    # 10:00+05:30 (04:30Z) happened BEFORE 06:00Z even though "10:00" > "06:00".
    post_symptom(client, symptom="later", timestamp="2026-01-10T06:00:00Z")
    post_symptom(client, symptom="earlier", timestamp="2026-01-10T10:00:00+05:30")

    assert [i["symptom"] for i in history(client).json()["items"]] == ["earlier", "later"]


def test_equal_timestamps_are_tie_broken_by_id(client: TestClient) -> None:
    same_time = BASE.isoformat()
    ids = [
        post_symptom(client, symptom=f"entry-{n}", timestamp=same_time).json()["id"]
        for n in range(3)
    ]

    asc_ids = [i["id"] for i in history(client).json()["items"]]
    desc_ids = [i["id"] for i in history(client, order="desc").json()["items"]]

    assert asc_ids == sorted(ids)
    assert desc_ids == sorted(ids, reverse=True)


def test_patients_are_isolated_from_each_other(client: TestClient) -> None:
    post_symptom(client, patient_id="alice", symptom="Alice symptom")
    post_symptom(client, patient_id="bob", symptom="Bob symptom 1")
    post_symptom(client, patient_id="bob", symptom="Bob symptom 2")

    alice = history(client, "alice").json()
    bob = history(client, "bob").json()

    assert alice["count"] == 1
    assert {i["patient_id"] for i in alice["items"]} == {"alice"}
    assert bob["count"] == 2
    assert {i["patient_id"] for i in bob["items"]} == {"bob"}


def test_patient_ids_are_case_sensitive(client: TestClient) -> None:
    post_symptom(client, patient_id="Alice")
    assert history(client, "alice").json()["count"] == 0


def test_unknown_patient_returns_empty_list_not_404(client: TestClient) -> None:
    response = history(client, "nobody-yet")

    assert response.status_code == 200
    assert response.json() == {"patient_id": "nobody-yet", "count": 0, "items": []}


def test_returned_datetimes_are_utc(client: TestClient) -> None:
    post_symptom(client, timestamp="2026-01-10T10:00:00+05:30")
    item = history(client).json()["items"][0]
    assert item["timestamp"].endswith(("Z", "+00:00"))
    assert item["created_at"].endswith(("Z", "+00:00"))


@pytest.mark.parametrize("order", ["ascending", "DESC", "", "1"])
def test_invalid_order_param_is_rejected(client: TestClient, order: str) -> None:
    error = assert_validation_error(history(client, order=order), "order")
    assert error["details"][0]["message"] == "Order must be either 'asc' or 'desc'"


@pytest.mark.parametrize(
    "patient_id",
    [
        pytest.param("a b", id="space"),
        pytest.param("<x>", id="html"),
        pytest.param("x" * 65, id="too-long"),
        pytest.param("p1%27--", id="quote"),
    ],
)
def test_invalid_patient_id_in_path_is_rejected(client: TestClient, patient_id: str) -> None:
    assert_validation_error(history(client, patient_id), "patient_id")
