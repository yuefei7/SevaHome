"""Fill an empty test database with made-up people, bookings and chats.

Usage, from the backend folder, after `alembic upgrade head` on that database:
    DATABASE_URL=postgresql://.../sewahome_load python -m loadtest.seed

Everyone's password is PASSWORD. Never run this on the live site's database.
"""

import io
import os
import random
import sys
import uuid
from datetime import UTC, datetime, time, timedelta

from PIL import Image
from sqlalchemy import func, insert, select, text
from sqlalchemy.dialects.postgresql import Range

from app.core.database import SessionLocal, engine
from app.core.security import hash_password
from app.models import (
    Address,
    AvailabilityRule,
    Booking,
    BookingStatus,
    BookingStatusHistory,
    Conversation,
    CustomerProfile,
    District,
    Message,
    Notification,
    NotificationType,
    Payment,
    PaymentMethod,
    PaymentStatus,
    ProviderProfile,
    ProviderService,
    Review,
    Role,
    ServiceCategory,
    StoredFile,
    User,
    VerificationStatus,
)
from app.utils.nepal_time import nepal_date, nepal_datetime

PASSWORD = "load-test-only-9"
CUSTOMERS = 2000
WORKERS = 500
PAST_BOOKINGS = 10_000
OPEN_BOOKINGS = 1000
MESSAGES_EACH = 4

FIRST = "Asha Bikash Sita Ram Gita Hari Maya Suresh Anita Dipak Kopila Nabin Puja Rajan".split()
LAST = "Tamang Rai Shrestha Gurung Magar Thapa Karki Maharjan Lama Adhikari".split()
BIO = "I have worked in homes across the valley and I am careful, friendly and on time. "


def _photo() -> bytes:
    """About as large as a real photo after the app has made it smaller."""
    output = io.BytesIO()
    noise = Image.frombytes("RGB", (80, 80), os.urandom(80 * 80 * 3))
    noise.resize((640, 640), Image.Resampling.BICUBIC).save(output, "JPEG", quality=85)
    return output.getvalue()


def _name(rng: random.Random) -> str:
    return f"{rng.choice(FIRST)} {rng.choice(LAST)}"


def main() -> None:
    if "load" not in engine.url.database:
        sys.exit("Refusing to run: the database name must contain 'load'")
    rng = random.Random(1)
    now = datetime.now(UTC)
    today = nepal_date(now)
    rows: dict[type, list[dict]] = {}

    def add(model, **values) -> uuid.UUID:
        id = uuid.uuid4()
        rows.setdefault(model, []).append({"id": id, **values})
        return id

    with SessionLocal() as db:
        if db.scalar(select(func.count()).select_from(User)):
            sys.exit("Refusing to run: this database already has users in it")
        categories = list(
            db.scalars(select(ServiceCategory.id).where(~ServiceCategory.is_care_service))
        )
        password_hash = hash_password(PASSWORD)

        def person(kind: str, number: int, role: Role) -> uuid.UUID:
            prefix = {"customer": "984", "worker": "980", "admin": "970"}[kind]
            return add(
                User,
                email=f"{kind}{number}@example.com",
                phone=f"+977{prefix}{number:07d}",
                password_hash=password_hash,
                role=role,
            )

        person("admin", 0, Role.ADMIN)
        customers, workers = [], []
        for n in range(CUSTOMERS):
            user = person("customer", n, Role.CUSTOMER)
            profile = add(CustomerProfile, user_id=user, full_name=_name(rng))
            address = add(
                Address,
                customer_id=profile,
                district=rng.choice(list(District)),
                municipality="Lalitpur Metropolitan City",
                ward_no=rng.randint(1, 29),
                tole="Pulchowk",
            )
            customers.append((user, profile, address))
        for n in range(WORKERS):
            user = person("worker", n, Role.PROVIDER)
            photo = add(StoredFile, content_type="image/jpeg", data=_photo())
            profile = add(
                ProviderProfile,
                user_id=user,
                full_name=_name(rng),
                bio=BIO * rng.randint(1, 4),
                years_experience=rng.randint(0, 20),
                district=rng.choice(list(District)),
                verification_status=VerificationStatus.APPROVED,
                photo_id=photo,
            )
            jobs = {
                category: rng.randrange(20000, 80000, 1000)
                for category in rng.sample(categories, 3)
            }
            for category, rate in jobs.items():
                add(
                    ProviderService,
                    provider_id=profile,
                    category_id=category,
                    hourly_rate_paisa=rate,
                )
            for weekday in range(7):
                add(
                    AvailabilityRule,
                    provider_id=profile,
                    weekday=weekday,
                    start_time=time(8),
                    end_time=time(18),
                )
            workers.append((user, profile, jobs))

        def book(n: int, day_offset: int, status: BookingStatus) -> None:
            """Booking n takes the first two hours of a day that no other one of this worker has."""
            worker_user, worker, jobs = workers[n % WORKERS]
            customer_user, customer, address = customers[rng.randrange(CUSTOMERS)]
            category = rng.choice(list(jobs))
            start = nepal_datetime(today + timedelta(days=day_offset), time(8)).astimezone(UTC)
            finished = status == BookingStatus.COMPLETED
            asked = min(start, now) - timedelta(hours=rng.randint(1, 20))
            price = jobs[category] * 2
            booking = add(
                Booking,
                customer_id=customer,
                provider_id=worker,
                category_id=category,
                address_id=address,
                slot=Range(start, start + timedelta(hours=2)),
                hours=2,
                price_paisa=price,
                status=status,
                commission_paisa=price // 10 if finished else None,
                customer_confirmed_at=start + timedelta(hours=3) if finished else None,
                created_at=asked,
            )
            add(
                BookingStatusHistory,
                booking_id=booking,
                to_status=status,
                changed_by=worker_user,
                created_at=asked,
            )
            chat = add(Conversation, booking_id=booking)
            for m in range(MESSAGES_EACH):
                add(
                    Message,
                    conversation_id=chat,
                    sender_id=customer_user if m % 2 else worker_user,
                    body="Namaste, please come to the blue gate next to the shop.",
                    created_at=asked + timedelta(minutes=m),
                    read_at=now if finished else None,
                )
            for user in (customer_user, worker_user):
                add(
                    Notification,
                    user_id=user,
                    type=NotificationType.BOOKING_ACCEPTED,
                    payload={
                        "booking_id": str(booking),
                        "service": "Cleaning",
                        "start": start.isoformat(),
                        "other_name": "Asha Tamang",
                        "by": "provider",
                    },
                    created_at=asked,
                    read_at=now if finished else None,
                )
            if finished:
                add(
                    Payment,
                    booking_id=booking,
                    method=PaymentMethod.CASH,
                    status=PaymentStatus.PAID,
                    amount_paisa=price,
                    created_at=asked,
                )
                add(
                    Review,
                    booking_id=booking,
                    customer_id=customer,
                    provider_id=worker,
                    rating=rng.randint(3, 5),
                    comment="Careful and friendly work. I will ask again.",
                    created_at=start + timedelta(hours=4),
                )

        for n in range(PAST_BOOKINGS):
            book(n, -1 - n // WORKERS, BookingStatus.COMPLETED)
        for n in range(OPEN_BOOKINGS):
            status = BookingStatus.ACCEPTED if n % 2 else BookingStatus.PENDING
            book(n, 2 + n // WORKERS, status)

        for model, values in rows.items():
            db.execute(insert(model), values)
        db.execute(
            text(
                "UPDATE provider_profiles p SET rating_avg = r.average, rating_count = r.total "
                "FROM (SELECT provider_id, round(avg(rating), 2) AS average, count(*) AS total "
                "FROM reviews GROUP BY provider_id) r WHERE r.provider_id = p.id"
            )
        )
        db.commit()
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        connection.execute(text("ANALYZE"))
    print(", ".join(f"{len(values)} {model.__tablename__}" for model, values in rows.items()))


if __name__ == "__main__":
    main()
