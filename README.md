# Sewa Home

A home service marketplace that connects households in Kathmandu Valley with part-time
domestic workers. FastAPI and PostgreSQL on the backend, React on the frontend.

## What works so far

- Customers and workers (providers) can register, log in, log out and edit their profile.
- Administrators can log in and see the list of users.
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

## Where things are

| Folder | What it holds |
| --- | --- |
| `backend/app/routers` | API endpoints: read the request, check the role, return a response |
| `backend/app/services` | Business rules |
| `backend/app/models` | Database tables |
| `backend/app/schemas` | Request and response shapes, with validation |
| `backend/app/dependencies` | Database session, signed-in user and role checks |
| `backend/alembic/versions` | Database migrations |
| `frontend/src/pages` | Screens, grouped by role |
| `frontend/src/api` | Calls to the backend |
| `frontend/src/auth` | Signed-in state and page access by role |

After changing a model, create a migration, read it, then apply it:

```sh
alembic revision --autogenerate -m "describe the change"
alembic upgrade head
```

## How login works

- Passwords are hashed with Argon2id.
- Logging in returns an access token that lasts 15 minutes. The browser keeps it in memory only.
- A second token, valid for 7 days, sits in an httpOnly cookie and is used to get new access
  tokens. The database stores only its hash, in `refresh_tokens`.
- Every request checks that the session is still open, so logging out or suspending an account
  takes effect at once.
- Login allows 5 tries a minute per IP address, and registration allows 10.

Before hosting the site, set `COOKIE_SECURE=true`, `CORS_ORIGINS` to the real address, and a new
`JWT_SECRET`. If the API runs behind a proxy, also set uvicorn's `--forwarded-allow-ips`, or the
rate limit will treat all visitors as one.
