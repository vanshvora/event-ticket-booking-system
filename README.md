# Event Ticket Booking System

Afterhours is an event ticketing app built with React, Tailwind CSS, and a Django REST API. Customers can discover upcoming events, filter by venue, category, dates, and price, then book tickets and manage their bookings. Staff use a separate dashboard to add, edit, and delete events and increase seat inventory. Local development uses SQLite. The hosted API uses PostgreSQL on Neon.

[Live application](https://afterhours-ticketing.vercel.app/) · [Deployment and Docker setup](DEPLOYMENT.md) · [Test report](test-report/README.md)

## Application screenshots

These screenshots use sample events and accounts from the isolated browser test database.

| Event discovery | Booking confirmed |
| --- | --- |
| ![Upcoming events with venue, category, and price filters](screenshots/discovery.png) | ![Ticket confirmation showing quantity and total](screenshots/booking-confirmed.png) |

| My bookings | Staff event management |
| --- | --- |
| ![A customer's booking history with a confirmed ticket and cancellation action](screenshots/my-bookings.png) | ![Staff dashboard showing event and seat management actions](screenshots/staff-events.png) |

## Run the backend locally

From the repository root in PowerShell, install the dependencies and create a local environment file on first setup.

```powershell
cd backend
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\venv\Scripts\python.exe -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Set `SECRET_KEY` in `backend/.env` to the generated value. Keep `.env` local. On an existing checkout, reuse your virtual environment and `.env`.

```powershell
.\venv\Scripts\python.exe manage.py migrate
.\venv\Scripts\python.exe manage.py runserver
```

The API listens at `http://127.0.0.1:8000`. Use `Authorization: Bearer <access-token>` on authenticated routes.

For staff-only operations such as event writes and seat management, optionally create a local superuser with `.\venv\Scripts\python.exe manage.py createsuperuser`.

| Method and path | Access | Inputs |
| --- | --- | --- |
| `GET /api/schema` | Public | Returns the OpenAPI schema |
| `POST /api/auth/register` | Public | `email`, `password`, optional `first_name` and `last_name` |
| `POST /api/auth/login` | Public | `email`, `password` |
| `POST /api/auth/verify-email` | Public | `challenge`, `code` |
| `POST /api/auth/resend-email-code` | Public | `challenge` |
| `POST /api/auth/forgot-password` | Public | `email` |
| `POST /api/auth/verify-reset-code` | Public | `challenge`, `code` |
| `POST /api/auth/reset-password` | Public | `challenge`, `reset_token`, `password`, `confirm_password` |
| `POST /api/auth/refresh` | Refresh token | `refresh` |
| `GET /api/auth/me` | Signed in | Returns the current profile and `is_staff` |
| `GET /api/events` | Signed in | Lists upcoming events |
| `GET /api/events/search` | Signed in | `name`, `venue`, `category`, `date_from`, `date_to`, `min_price`, `max_price` |
| `POST /api/events` and `PUT /api/events/{id}` | Staff | `event_code`, `name`, `venue`, `category`, `starts_at`, `ticket_price`, `seats_available` |
| `DELETE /api/events/{id}` | Staff | Events with bookings cannot be deleted |
| `POST /api/events/{id}/add-seats` | Staff | `{"seats": 50}` |
| `POST /api/events/{id}/book` | Signed in | `{"tickets": 2}` |
| `GET /api/bookings/me` | Signed in | Lists the current user's bookings |
| `POST /api/bookings/{id}/cancel` | Booking owner | Available before the event starts |

Send JSON for requests with a body. Use an ISO 8601 timestamp with an offset for `starts_at`. Date filters use `YYYY-MM-DD` in the project's `Asia/Kolkata` timezone. Date and price bounds are inclusive.

Run the backend tests from `backend`.

```powershell
.\venv\Scripts\python.exe -m pytest
```

## Run Afterhours locally

Start Django using the backend instructions above. Open a second terminal from the repository root and run the frontend.

```powershell
cd frontend
npm ci
npm run dev
```

Open http://127.0.0.1:5173. Sign in with a staff account to create an event and manage seat inventory. Use a separate browser session or sign out and register a regular account to test booking and cancellation.

Vite proxies `/api` to Django at `http://127.0.0.1:8000` by default. To use a different backend when building for a host, set `VITE_API_BASE_URL` to the backend origin before running `npm run build`. For a same-origin deployment, route `/api` to Django and serve `frontend/dist` for the app.

For hosted Django, follow the Render, Neon, Brevo, and Vercel settings in [DEPLOYMENT.md](DEPLOYMENT.md). The React app uses `GET /api/events/{id}` for direct links, `GET /api/events/manage` for staff inventory, and `PATCH /api/events/{id}` for staff metadata edits. Use the seat endpoint to increase inventory independently.

From `frontend`, run `npm test`, `npm run lint`, and `npm run build`. To run the browser tests in PowerShell against an isolated Django database, use the local backend virtual environment and installed Microsoft Edge.

```powershell
$env:E2E_PYTHON = '../backend/venv/Scripts/python.exe'
$env:E2E_PREVIEW = '1'
npm run build
npm run test:e2e
```

## My AI Usage

I used ChatGPT through Codex to plan the API, write and debug Django tests, implement React screens, and review deployment settings and authentication flows. For example, Codex helped test that an invalid ticket quantity leaves inventory unchanged and exercised booking and cancellation in a browser against an isolated database. I used ImageGen to create two original editorial photographs that illustrate event categories.

AI shortened the iteration cycle by helping turn requirements into test cases and identify failures across the API and browser. I use the test results and visual checks to evaluate its suggestions. I make the product and deployment decisions and review what gets published. The Git history documents the development steps and includes AI co-author trailers where they were recorded. Original chat exports or share links for submission belong in `prompts/`.
