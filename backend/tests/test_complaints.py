import pytest

TEXT = "The kitchen was left dirty."


@pytest.fixture
def complain(client):
    def complain(booking, headers, description=TEXT):
        data = {"booking_id": booking["id"], "description": description}
        return client.post("/complaints", headers=headers, json=data)

    return complain


@pytest.fixture
def answer(client, admin_headers):
    def answer(id, status="resolved", text="We spoke to the worker."):
        body = {"status": status, "answer": text}
        return client.patch(f"/admin/complaints/{id}", headers=admin_headers, json=body)

    return answer


def _waiting(client, admin_headers, status="open"):
    return client.get(f"/admin/complaints?status={status}", headers=admin_headers).json()


def test_a_complaint_from_start_to_answer(
    client, finished, complain, answer, customer_headers, worker, admin_headers
):
    sent = complain(finished, customer_headers)
    assert sent.status_code == 201
    assert sent.json()["complaints"][0]["description"] == TEXT
    assert not sent.json()["can_complain"]
    assert complain(finished, customer_headers).status_code == 409

    (item,) = _waiting(client, admin_headers)["items"]
    assert item["raised_by"]["full_name"] == "Asha Tamang"
    assert item["about"]["full_name"] == "Bikash Rai"
    assert item["booking"]["service"] == "Cooking"

    assert answer(item["id"]).json()["status"] == "resolved"
    assert answer(item["id"]).status_code == 409
    assert _waiting(client, admin_headers)["total"] == 0
    assert _waiting(client, admin_headers, "resolved")["total"] == 1

    note = client.get("/notifications", headers=customer_headers).json()["items"][0]
    assert note["type"] == "complaint_answered"
    assert note["payload"]["booking_id"] == finished["id"]
    seen = client.get(f"/bookings/{finished['id']}", headers=customer_headers).json()
    assert seen["complaints"][0]["answer"] == "We spoke to the worker."
    assert seen["can_complain"]


def test_the_other_side_never_learns_of_it(
    client, finished, complain, answer, customer_headers, worker, admin_headers
):
    before = client.get("/notifications", headers=worker["headers"]).json()["total"]
    complain(finished, customer_headers)
    seen = client.get(f"/bookings/{finished['id']}", headers=worker["headers"]).json()
    assert seen["complaints"] == []
    assert seen["can_complain"]

    # The worker can have one of their own at the same time.
    assert complain(finished, worker["headers"], "Was not paid in full").status_code == 201
    first, second = _waiting(client, admin_headers)["items"]
    assert second["about"]["full_name"] == "Asha Tamang"
    answer(first["id"])
    after = client.get("/notifications", headers=worker["headers"]).json()["total"]
    assert after == before


def test_who_can_complain(client, booking, complain, make_client, customer_data, admin_headers):
    data = customer_data | {"email": "other@example.com", "phone": "9841000000"}
    token = make_client().post("/auth/register/customer", json=data).json()["access_token"]
    stranger = {"Authorization": f"Bearer {token}"}
    assert complain(booking, stranger).status_code == 404
    assert complain(booking, admin_headers).status_code == 403
    assert client.get("/admin/complaints", headers=stranger).status_code == 403


def test_bad_values(booking, complain, answer, customer_headers, client, admin_headers):
    assert complain(booking, customer_headers, "  short   ").status_code == 422
    complain(booking, customer_headers)
    id = _waiting(client, admin_headers)["items"][0]["id"]
    assert answer(id, status="open").status_code == 422
    assert answer(id, text="").status_code == 422
    assert answer("00000000-0000-0000-0000-000000000000").status_code == 404
