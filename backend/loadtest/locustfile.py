"""Made-up visitors, customers, workers and one administrator using the site at once.

Fill the database with loadtest/seed.py first. The README says how to run this.
"""

import random
from datetime import UTC, datetime, timedelta
from itertools import count

from locust import HttpUser, between, events, task

from app.utils.nepal_time import nepal_date
from loadtest.seed import CUSTOMERS, PASSWORD, WORKERS

API = "/api/v1"
TARGET_MS = 2000
_visitors = count(1)
_customers = iter(random.sample(range(CUSTOMERS), CUSTOMERS))
_workers = iter(random.sample(range(WORKERS), WORKERS))


class Person(HttpUser):
    abstract = True
    wait_time = between(1, 5)  # seconds to read a page before the next click

    def on_start(self) -> None:
        # The login limit counts addresses, and here everyone shares one. The server reads
        # this header only because the test sets CLIENT_IP_HEADER.
        n = next(_visitors)
        self.client.headers["X-Test-Address"] = f"10.0.{n // 256}.{n % 256}"
        self.get("/", "")
        self.get("/services")

    def get(self, path: str, prefix: str = API, name: str | None = None):
        return self.client.get(prefix + path, name=prefix + (name or path))

    def post(self, path: str, body: dict | None = None, name: str | None = None):
        return self.client.post(API + path, json=body, name=API + (name or path))

    def log_in(self, email: str) -> None:
        answer = self.post("/auth/login", {"email": email, "password": PASSWORD}).json()
        self.client.headers["Authorization"] = f"Bearer {answer['access_token']}"

    def every_page(self) -> None:
        self.get("/notifications/unread")

    def look_for_worker(self) -> str:
        filters = random.choice(
            [
                "",
                "&sort=rating",
                "&district=Lalitpur",
                "&q=sita",
                f"&date={nepal_date(datetime.now(UTC)) + timedelta(days=5)}",
            ]
        )
        found = self.get(f"/providers?limit=12{filters}", name="/providers?...").json()["items"]
        for worker in random.sample(found, min(3, len(found))):
            if worker["photo_url"]:
                self.get(worker["photo_url"], "", name=f"{API}/photos/[id]")
        return random.choice(found)["id"]

    def open_worker(self) -> tuple[str, list[dict], dict]:
        id = self.look_for_worker()
        worker = self.get(f"/providers/{id}", name="/providers/[id]").json()
        self.get(f"/providers/{id}/reviews", name="/providers/[id]/reviews")
        day = nepal_date(datetime.now(UTC)) + timedelta(days=random.randint(5, 55))
        slots = self.get(
            f"/providers/{id}/slots?date={day}", name="/providers/[id]/slots?date=..."
        ).json()
        return id, slots, worker["services"][0]["category"]


class Visitor(Person):
    weight = 3

    @task
    def browse(self) -> None:
        self.open_worker()


class Member(Person):
    """What customers and workers both do."""

    abstract = True

    @task(3)
    def bookings(self) -> None:
        self.every_page()
        items = self.get("/bookings?limit=10&open=true", name="/bookings?...").json()["items"]
        if items:
            self.get(f"/bookings/{items[0]['id']}", name="/bookings/[id]")

    @task(2)
    def chat(self) -> None:
        self.every_page()
        for chat in self.get("/conversations").json()["items"][:1]:
            url, name = f"/conversations/{chat['id']}", "/conversations/[id]"
            self.get(url, name=name)
            self.get(f"{url}/messages", name=f"{name}/messages")
            self.post(f"{url}/read", name=f"{name}/read")
            if chat["can_send"]:
                self.post(f"{url}/messages", {"body": "I will be there"}, f"{name}/messages")

    @task
    def notifications(self) -> None:
        self.get("/notifications")


class Customer(Member):
    weight = 5

    def on_start(self) -> None:
        super().on_start()
        self.log_in(f"customer{next(_customers)}@example.com")

    @task(4)
    def find_and_book(self) -> None:
        self.every_page()
        provider_id, slots, category = self.open_worker()
        addresses = self.get("/customers/me/addresses").json()
        if slots and random.random() < 0.3:
            booking = {
                "provider_id": provider_id,
                "category_id": category["id"],
                "address_id": addresses[0]["id"],
                "start": random.choice(slots)["start"],
                "hours": 1,
            }
            with self.client.post(
                f"{API}/bookings", json=booking, name=f"{API}/bookings", catch_response=True
            ) as answer:
                if answer.status_code == 409:
                    answer.success()  # Someone else took that hour first, as in real life.


class Worker(Member):
    weight = 2

    def on_start(self) -> None:
        super().on_start()
        self.log_in(f"worker{next(_workers)}@example.com")

    @task
    def dashboard(self) -> None:
        self.every_page()
        for path in ("/providers/me", "/providers/me/services", "/providers/me/commission"):
            self.get(path)


class Admin(Person):
    fixed_count = 1

    def on_start(self) -> None:
        super().on_start()
        self.log_in("admin0@example.com")

    @task
    def look_around(self) -> None:
        self.get("/admin/analytics")
        for page in ("users", "bookings", "payments", "reviews", "commission"):
            self.get(f"/admin/{page}?limit=20", name=f"/admin/{page}")


@events.quitting.add_listener
def check_target(environment, **_) -> None:
    """End with an error if the proposal's target is missed."""
    total = environment.stats.total
    p95 = total.get_response_time_percentile(0.95) or 0
    met = total.num_requests > 0 and total.num_failures == 0 and p95 <= TARGET_MS
    print(
        f"{total.num_requests} requests, {total.num_failures} failed, "
        f"95% answered within {p95:.0f} ms (target {TARGET_MS} ms): "
        f"{'met' if met else 'MISSED'}"
    )
    environment.process_exit_code = 0 if met else 1
