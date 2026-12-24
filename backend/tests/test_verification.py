from io import BytesIO

import pytest
from PIL import Image
from sqlalchemy import func, select

from app.models import AdminActivityLog, StoredFile
from tests.conftest import picture, submit_id

PDF = b"%PDF-1.7 test"


def _status(client, headers):
    return client.get("/providers/me", headers=headers).json()["verification_status"]


def _waiting(client, headers, status="pending"):
    page = client.get(f"/admin/verifications?status={status}", headers=headers).json()
    return page["items"]


def test_approval(client, provider_headers, admin_headers, db):
    assert client.get("/providers/me/verification", headers=provider_headers).json() is None
    assert submit_id(client, provider_headers).status_code == 201
    assert _status(client, provider_headers) == "pending"
    assert submit_id(client, provider_headers).status_code == 409

    [item] = _waiting(client, admin_headers)
    assert item["provider_name"] == "Bikash Rai"
    url = f"/admin/verifications/{item['id']}"
    document = client.get(f"{url}/document", headers=admin_headers)
    assert document.content == picture()
    assert document.headers["content-type"] == "image/jpeg"
    assert document.headers["cache-control"] == "no-store"

    assert client.post(f"{url}/approve", headers=admin_headers).json()["status"] == "approved"
    assert _status(client, provider_headers) == "approved"
    assert client.post(
        f"{url}/reject", headers=admin_headers, json={"reason": "Too late"}
    ).status_code == 409  # fmt: skip
    assert submit_id(client, provider_headers).status_code == 409
    actions = db.scalars(select(AdminActivityLog.action).order_by(AdminActivityLog.created_at))
    assert list(actions) == ["verification.view_document", "verification.approved"]


def test_rejection_and_a_second_try(client, provider_headers, admin_headers, db):
    submit_id(client, provider_headers)
    [first] = _waiting(client, admin_headers)
    url = f"/admin/verifications/{first['id']}"
    assert client.post(f"{url}/reject", headers=admin_headers, json={}).status_code == 422
    reason = {"reason": "The photo is blurred"}
    assert client.post(f"{url}/reject", headers=admin_headers, json=reason).is_success
    mine = client.get("/providers/me/verification", headers=provider_headers).json()
    assert (mine["status"], mine["note"]) == ("rejected", "The photo is blurred")

    second = submit_id(client, provider_headers, PDF, document_type="passport")
    assert second.json()["status"] == "pending"
    mine = client.get("/providers/me/verification", headers=provider_headers).json()
    assert (mine["document_type"], mine["note"]) == ("passport", "")
    # Only the new document is kept.
    assert db.scalar(select(func.count()).select_from(StoredFile)) == 1
    assert client.get(f"{url}/document", headers=admin_headers).status_code == 404
    [old] = _waiting(client, admin_headers, "rejected")
    assert old["has_document"] is False


@pytest.mark.parametrize(
    ("content", "fields", "field"),
    [
        (b"<html><script>alert(1)</script></html>", {}, "file"),
        (b"", {}, "file"),
        (picture()[:300], {}, "file"),
        (picture("GIF"), {}, "file"),
        (PDF + b"x" * 5 * 1024 * 1024, {}, "file"),
        (PDF, {"consent": "false"}, "consent"),
        (PDF, {"document_type": "library_card"}, "document_type"),
    ],
    ids=["html", "empty", "broken", "gif", "too-large", "no-consent", "unknown-type"],
)
def test_bad_submissions_are_refused(client, provider_headers, content, fields, field):
    response = submit_id(client, provider_headers, content, **fields)
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][-1] == field
    assert _status(client, provider_headers) == "unsubmitted"


def test_very_large_requests_are_cut_off(client, provider_headers):
    assert submit_id(client, provider_headers, PDF + b"x" * 6 * 1024 * 1024).status_code == 413
    big = {"bio": "x" * 2 * 1024 * 1024}
    assert client.patch("/providers/me", headers=provider_headers, json=big).status_code == 413


def test_a_picture_with_too_many_pixels_is_refused(client, provider_headers):
    huge = picture("PNG", (5000, 4000))
    response = submit_id(client, provider_headers, huge)
    assert "too many pixels" in response.json()["detail"][0]["msg"]
    # The same size is fine as a JPEG, because phones save photos like that.
    assert submit_id(client, provider_headers, picture(size=(5000, 4000))).status_code == 201


def test_only_admins_reach_documents(client, provider_headers, customer_headers, admin_headers, db):
    submit_id(client, provider_headers)
    [item] = _waiting(client, admin_headers)
    url = f"/admin/verifications/{item['id']}/document"
    assert client.get(url).status_code == 401
    assert client.get(url, headers=customer_headers).status_code == 403
    assert client.get(url, headers=provider_headers).status_code == 403
    # Not even by its id through the public photo address.
    file_id = db.scalar(select(StoredFile.id))
    assert client.get(f"/photos/{file_id}").status_code == 404


def test_name_is_fixed_once_the_id_is_sent(client, provider_headers):
    def rename(name):
        return client.patch(
            "/providers/me", headers=provider_headers, json={"full_name": name, "bio": "Hi"}
        )

    assert rename("Bikash K Rai").status_code == 200
    submit_id(client, provider_headers)
    assert rename("Someone Else").status_code == 409
    assert rename("Bikash K Rai").status_code == 200  # unchanged, so the rest can be saved


def test_profile_photo_is_resized_and_cleaned(client, provider_headers, db):
    exif = Image.Exif()
    exif[0x010F] = "PhoneMaker"

    def upload(content):
        return client.post(
            "/providers/me/photo", headers=provider_headers, files={"file": ("me.png", content)}
        )

    first = upload(picture(exif=exif)).json()["photo_url"]
    photo = client.get(first.removeprefix("/api/v1"))
    image = Image.open(BytesIO(photo.content))
    assert (image.format, image.size) == ("JPEG", (640, 640))
    assert b"PhoneMaker" not in photo.content

    second = upload(picture("PNG")).json()["photo_url"]
    assert second != first
    assert client.get(first.removeprefix("/api/v1")).status_code == 404
    assert db.scalar(select(func.count()).select_from(StoredFile)) == 1
    assert upload(PDF).status_code == 422


def test_admin_finds_providers_who_have_not_sent_an_id(
    client, provider_headers, customer_headers, admin_headers
):
    def missing():
        url = "/admin/users?verification_status=unsubmitted"
        return [
            user["full_name"] for user in client.get(url, headers=admin_headers).json()["items"]
        ]

    assert missing() == ["Bikash Rai"]
    submit_id(client, provider_headers)
    assert missing() == []
