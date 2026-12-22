def test_customer_updates_profile(client, customer_headers):
    response = client.patch(
        "/customers/me", headers=customer_headers, json={"full_name": "Asha Lama"}
    )
    assert response.status_code == 200
    assert response.json() == {
        "full_name": "Asha Lama",
        "email": "asha@example.com",
        "phone": "+9779841234567",
    }
    assert client.get("/customers/me", headers=customer_headers).json() == response.json()


def test_provider_updates_profile(client, provider_headers):
    changes = {"bio": "Deep cleaning.", "district": "Bhaktapur", "years_experience": 6}
    response = client.patch("/providers/me", headers=provider_headers, json=changes)
    assert response.status_code == 200
    assert response.json().items() >= changes.items()


def test_provider_cannot_verify_themselves(client, provider_headers):
    response = client.patch(
        "/providers/me", headers=provider_headers, json={"verification_status": "approved"}
    )
    assert response.json()["verification_status"] == "unsubmitted"


def test_phone_change_cannot_take_another_users_number(client, customer_headers, provider_headers):
    response = client.patch("/providers/me", headers=provider_headers, json={"phone": "9841234567"})
    assert response.status_code == 409
    assert response.json()["detail"][0]["loc"] == ["body", "phone"]


def test_null_is_not_a_valid_update(client, customer_headers):
    response = client.patch("/customers/me", headers=customer_headers, json={"full_name": None})
    assert response.status_code == 422
