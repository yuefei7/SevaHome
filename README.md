# Sewa Home

A home service marketplace that connects households in Kathmandu Valley with part-time
domestic workers. FastAPI and PostgreSQL on the backend, React on the frontend.

## What works so far

- Customers and workers (providers) can register, log in, log out and edit their profile.
- Workers choose the jobs they are interested in when they register. The administrator sees them
  with the worker's ID. Workers set an hourly price for each job afterwards, and customers can see
  a job only once it has a price. Workers can also add a photo.
- New workers are taken straight to the ID upload. An administrator approves or rejects the ID and
  can see which workers have not sent one yet.
- Anyone can browse services and search verified workers by name, service, district and price.
- Workers set their weekly working hours, and customers book a free time in whole hours.
- A booking moves from request to accepted, confirmed, in progress and finished, and either side
  can cancel it within the rules below. Two people can never book the same worker at the same time.
- The two sides of a booking can chat, and see when the other is online, typing or has read a message.
- New requests, changes of status, messages and ID decisions appear at once, without reloading.
- Customers pay in cash, through eSewa's test site, or with a pretend payment. Only cash is real
  money. Workers mark when they have received the cash.
- After confirming that the work is done, customers can rate the worker from 1 to 5 stars and write a
  review. Search can filter and sort by rating.
- Workers pay no commission on their first 3 finished jobs, and 10% of each job after those.
- Administrators can see the list of users, payments and commission, check IDs, hide reviews, and add, edit or
  hide services.
- Customers and workers who forget their password can get a link by email to choose a new one.
- Administrators can suspend customers and workers, answer complaints, see every booking, and read
  statistics and a log of what administrators did.
- Customers and workers can report a problem with a booking, and read the answer there.
- Each role can reach only its own pages and API routes.

## Set up

You need Python 3.12 or newer, Node.js 22 or newer, and PostgreSQL 16 (or Docker).

### 1. Database

With Docker, from the project folder:

```sh
docker compose up -d
```

Without Docker, open `psql` as the `postgres` user and run:

```sql
CREATE ROLE sewahome LOGIN PASSWORD 'sewahome';
CREATE DATABASE sewahome OWNER sewahome;
```

### 2. Backend

```sh
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env             # Windows: copy .env.example .env
```

Generate a secret and paste it after `JWT_SECRET=` in `.env`:

```sh
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Create the tables and start the API:

```sh
alembic upgrade head
uvicorn app.main:app --reload
```

The API documentation is at <http://localhost:8000/docs>.

### 3. Frontend

In a second terminal:

```sh
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>.

### 4. Administrator

There is no public sign-up for administrators. Create one from the `backend` folder:

```sh
python -m app.create_admin --email admin@example.com --phone 9800000000
```

## Tests

The tests use their own database and empty it before every test. Create it once:

```sh
docker compose exec db createdb -U sewahome sewahome_test
# without Docker, in psql: CREATE DATABASE sewahome_test OWNER sewahome;
```

Then, from the `backend` folder:

```sh
pytest
ruff check .
```

To check the frontend, run `npm run build` in `frontend`.

`tests/test_access.py` lists every API route with the roles that may use it. A new route fails the
tests until it is added there.

### Speed test

`loadtest` fills a separate database with 2,501 made-up accounts and 11,000 bookings, then has
made-up people use the site at once. The target is that 95% of requests are answered within two
seconds. **Never run it against the live site or its database.** From the `backend` folder, after
`npm run build` in `frontend`:

```sh
pip install locust==2.48.0
# In psql: CREATE DATABASE sewahome_load OWNER sewahome;
export DATABASE_URL=postgresql://sewahome:sewahome@localhost:5432/sewahome_load
alembic upgrade head
python -m loadtest.seed
FRONTEND_DIR=../frontend/dist CLIENT_IP_HEADER=X-Test-Address uvicorn app.main:app --no-access-log
```

In a second terminal, with the same `DATABASE_URL`, for 50 people during one minute:

```sh
locust -f loadtest/locustfile.py --headless -u 50 -r 20 -t 60s -H http://localhost:8000
```

## Put it online

The app needs a host that runs Python and PostgreSQL. GitHub Pages only serves static files, so
it cannot run this project. `render.yaml` describes everything [Render](https://render.com) needs:
one web service, built from the `Dockerfile`, that serves both the API and the website, and one
database.

1. Sign in to Render with GitHub and choose **New > Blueprint**.
2. Pick this repository and the branch that has `render.yaml`, then choose **Apply**.
3. When the deploy finishes, open the `onrender.com` address shown on the `sewa-home` service.

Render creates `JWT_SECRET` and connects the database by itself, and the tables are created or
updated on every start. On the free plan the site sleeps after 15 minutes without visitors and
takes about a minute to wake, and **the database expires 30 days after it is created**. Change
both `plan` values in `render.yaml` before storing anything you need to keep.

To create an administrator, copy the database's **External Database URL** from Render and run
this on your own computer, from the `backend` folder:

```sh
DATABASE_URL="paste-the-url-here" python -m app.create_admin --email admin@example.com --phone 9800000000
```

In Windows PowerShell, run `$env:DATABASE_URL="paste-the-url-here"` first, then the `python`
command. Never commit that URL.

### Password reset emails

The site sends these through [Brevo](https://www.brevo.com), which has a free plan. Until it is set
up, the "Forgot your password?" page says that emails cannot be sent.

1. Create a Brevo account, and add and verify your email address under **Senders**.
2. Create an API key under **SMTP & API**. It is a secret: never commit it or put it in a chat.
3. In Render, open the `sewa-home` service, then **Environment**, and add `BREVO_API_KEY` with the
   key and `EMAIL_FROM` with the verified address. Save, and let Render redeploy.

If an email does not arrive, the service's log in Render says why Brevo refused it. If Brevo's
**Authorized IPs** setting blocks the site, turn off blocking for API keys, because the free plan
on Render has no fixed address. On your own computer, `LOG_EMAILS=true` in `.env` prints the emails
in the API's terminal instead of sending them.

On another host, set the variables listed in `render.yaml`. Set `CLIENT_IP_HEADER` only to a
header that the host's proxy always overwrites, or visitors can get around the login limit.

## Where things are

| Folder | What it holds |
| --- | --- |
| `backend/app/routers` | API endpoints: read the request, check the role, return a response |
| `backend/app/services` | Business rules |
| `backend/app/models` | Database tables |
| `backend/app/schemas` | Request and response shapes, with validation |
| `backend/app/websocket` | Live connections, their tickets and the events sent over them |
| `backend/app/dependencies` | Database session, signed-in user and role checks |
| `backend/alembic/versions` | Database migrations |
| `frontend/src/pages` | Screens, grouped by role |
| `frontend/src/api` | Calls to the backend |
| `frontend/src/live` | The live connection, and the hook that pages use to react to events |
| `frontend/src/auth` | Signed-in state and page access by role |

After changing a model, create a migration, read it, then apply it:

```sh
alembic revision --autogenerate -m "describe the change"
alembic upgrade head
```

## How booking works

| Step | Who | Status after it |
| --- | --- | --- |
| Asks for a free time, up to 60 days ahead | Customer | `pending` |
| Accepts or declines | Worker | `accepted` or `rejected` |
| Chooses cash, or finishes an online payment | Customer | `confirmed` |
| Starts the job, from 30 minutes before its time | Worker | `in_progress` |
| Marks it as finished | Worker | `completed` |
| Confirms the work was done | Customer | `completed`, with `customer_confirmed_at` set |

- The customer can cancel up to 2 hours before the start. The worker can cancel an accepted or
  confirmed booking, and must give a reason.
- A request that is not answered within 24 hours, or before its start time, is cancelled
  automatically. So is an accepted booking that the customer has not confirmed by its start time.
  This happens the next time anyone opens or makes a booking, so it needs no background job.
- Every change of status adds a row to `booking_status_history`.
- Double booking is stopped twice: the API offers and accepts only free hours, and PostgreSQL has an
  exclusion constraint (`ex_bookings_no_overlap`) that refuses overlapping active bookings. The
  constraint needs the `btree_gist` extension, which the migration adds.
- Until the worker accepts, they see only the district. The address, phone numbers and care details
  are shared from then until the work is finished.
- Working hours and dates follow the clock in Nepal. The database stores UTC.
- The price is copied to the booking, so changing a rate later does not affect it.

## How payments work

- The customer chooses how to pay once the worker has accepted. The amount is always the price saved
  with the booking, never a number sent by the browser.
- **Cash** confirms the booking at once. The payment stays `pending` until the worker presses
  "I received the cash", from the start of the job.
- **eSewa** takes the customer to eSewa's test site (its sandbox), then back to Sewa Home. What the
  browser brings back is not trusted: the server asks eSewa itself, and confirms the booking only if
  eSewa names the same payment and amount as `COMPLETE`. If the customer closes eSewa's page after
  paying, the booking page offers to check again.
- An eSewa payment can arrive after the booking was closed or paid another way, such as from an old
  tab. It is then marked as `refunded` and does not change the booking.
- **Test payment** opens a pretend payment page, where the payment can go through or fail. The booking
  is confirmed only if it goes through. After a failed payment the customer can try again.
- Every try is a row in `payments`: `pending`, `paid`, `failed`, `cancelled` or `refunded`. PostgreSQL
  refuses a second payment for a booking that has one waiting or paid (`uq_payments_one_live`).
- Cancelling a booking cancels a waiting payment, and marks a paid online payment as `refunded`.
- **Commission:** a worker's first 3 finished jobs are free. From the 4th, 10% of the price goes to
  Sewa Home. The customer's price stays the same. The amount is saved in `bookings.commission_paisa`
  when the worker marks the job as finished. For cash jobs the worker owes it, until an administrator
  marks it as paid. For online payments it counts as already taken off. `FREE_JOBS` and `RATE_PERCENT`
  are in `commission_service.py`, and changing them does not alter finished jobs.
- **Set `TEST_PAYMENTS=false` before real customers use the site**, because it turns off
  eSewa's test site and the pretend payment, which confirm bookings without any money. On Render,
  change its value in `render.yaml`.
- Taking real money through eSewa needs a merchant account, whose product code and secret key must
  come from environment variables, never from the code. It also needs real refunds, since `refunded`
  is only a label here, and a regular check of payments that customers did not come back from.
- Khalti is not connected.

To try eSewa, sign in on its test site with the test ID, password and token listed under
"Credentials" in [eSewa's documentation](https://developer.esewa.com.np/pages/Epay-V2). Never use a
real eSewa account there.

## How reviews work

- Each booking can have one review, by its customer, after they confirm that the work was done. It
  cannot be changed later.
- Everyone can read reviews on the worker's page, with only the customer's first name.
- `rating_avg` and `rating_count` on the worker are worked out again in the same transaction as each
  change, so search needs no join.
- An administrator can hide a review, or show it again. A hidden review leaves the worker's page and
  rating, and each change is recorded in `admin_activity_logs`.

## How suspending and complaints work

- Suspending a customer or worker ends their sessions at once and keeps them from logging in. A
  suspended worker leaves the search. Administrators cannot be suspended.
- Their bookings that have not started are cancelled, and a paid test payment is marked as refunded.
  The other side reads only that the person is no longer available. A job that is in progress stays
  as it is. Letting someone back in does not bring cancelled bookings back.
- A suspension locks the user, and making a booking checks both users under a lock, so a booking
  made at the same moment is either refused or cancelled.
- Either side of a booking can report a problem, with one waiting report at a time. Only
  administrators see it. The API never shows it to the other side.
- An administrator closes a report as `resolved` or `dismissed` with an answer, which only the
  person who sent it can read.
- The reason for a suspension is kept in `admin_activity_logs`, which is shown under Activity.
- The numbers under Overview are counted when the page opens. Its days follow the clock in Nepal.

## How chat and live updates work

- Every booking has one chat, made together with the booking. Both sides can write from the request
  until the booking is declined, cancelled, or confirmed as done by the customer. After that the
  chat can still be read. A session can send 40 messages a minute.
- Each signed-in customer or worker has one WebSocket, `/api/v1/ws`. The browser first asks
  `POST /auth/ws-ticket` for a ticket that works once, within 30 seconds, so no lasting token is
  ever part of an address. Logging out closes the connection at once, and a suspended or expired
  session is closed within a minute.
- Everything is saved in PostgreSQL first and sent afterwards. If saving fails, nothing is sent.
- If the connection drops, the browser connects again by itself and loads what it missed.

| Event | Sent to | When |
| --- | --- | --- |
| `booking.created` | Worker | A customer asks for a time |
| `booking.status_changed` | Both sides | The booking changes, the work is confirmed, cash is received or a review is written |
| `message.new`, `message.read` | Both sides | A message is saved, or seen |
| `notification.new`, `notification.read` | The person | A notification is saved, or read |
| `presence.changed` | People with an open chat | Someone comes online or leaves |
| `typing` | The other side | Someone is writing |

- Whoever makes a change gets no notification of it. Chat messages are counted under Messages, not
  under Notifications.
- The list of connections is kept in memory, so **run one server process**. More than one would need
  Redis Pub/Sub to pass events between them.
- On Render's free plan, an open tab keeps the site awake, because it sends a small message every 30
  seconds.

## How ID checks and files work

- Only workers with an approved ID, an active account and at least one priced service appear in
  search.
- Uploads can be JPEG, PNG or (for IDs) PDF, up to 5 MB. The type is read from the file's
  contents, not from its name.
- Files are stored in the database, in `stored_files`, because Render's free plan wipes the
  server's disk on every restart. The free database holds 1 GB in total.
- ID documents can be opened only by administrators, and each view is recorded in
  `admin_activity_logs`. When a worker sends a new document after a rejection, the old one is
  deleted.
- Profile photos are public. They are saved again as small JPEGs, which removes hidden data such
  as the place where the photo was taken.
- A worker's name cannot change once their ID has been sent in, unless the ID is rejected.

**Use only made-up IDs on the demo site.**

## How login works

- Passwords are hashed with Argon2id, with the settings that OWASP recommends. A password saved with
  older settings is hashed again at the next login. Passwords on a list of commonly used ones are
  refused.
- Refused logins are written to the server's log with the visitor's address, but not the email.
- Logging in returns an access token that lasts 15 minutes. The browser keeps it in memory only.
- A second token, valid for 7 days, sits in an httpOnly cookie and is used to get new access
  tokens. The database stores only its hash, in `refresh_tokens`.
- Every request checks that the session is still open, so logging out or suspending an account
  takes effect at once.
- Login allows 5 tries a minute per IP address, and registration allows 10.
