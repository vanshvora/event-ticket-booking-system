# Event Ticket Booking System

The Django REST API supports email registration, JWT authentication, event management and search, ticket booking, and cancellation. The backend stores data in SQLite.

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
.\venv\Scripts\python.exe manage.py createsuperuser
.\venv\Scripts\python.exe manage.py runserver
```

The API listens at `http://127.0.0.1:8000`. Create a superuser once to test event writes and seat management. Use `Authorization: Bearer <access-token>` on authenticated routes.

| Method and path | Access | Inputs |
| --- | --- | --- |
| `POST /api/auth/register` | Public | `email`, `password`, optional `first_name` and `last_name` |
| `POST /api/auth/login` | Public | `email`, `password` |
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

Set `DEBUG=False` and use a production secret for hosted Django. Set `DJANGO_ALLOWED_HOSTS` and `DJANGO_CORS_ALLOWED_ORIGINS` to comma-separated lists for the deployed domains. Set `DJANGO_DB_PATH` to a SQLite file on a persistent volume. The React app uses `GET /api/events/{id}` for direct links, `GET /api/events/manage` for staff inventory, and `PATCH /api/events/{id}` for staff metadata edits. Use the seat endpoint to increase inventory independently.

From `frontend`, run `npm test`, `npm run lint`, and `npm run build`. To run the browser tests in PowerShell against an isolated Django database, use the local backend virtual environment and installed Microsoft Edge.

```powershell
$env:E2E_PYTHON = '../backend/venv/Scripts/python.exe'
$env:E2E_PREVIEW = '1'
npm run test:e2e
```

## My AI Usage

I used ChatGPT through Codex to help plan and implement the backend, write tests, investigate failures, and build and test the React frontend. I used ImageGen to create two original editorial photographs for Afterhours. The app uses them as category illustrations for events whose API records have no artwork field.

Codex ran the failing tests before the catalog implementation, exercised booking and cancellation in a browser against an isolated Django database, and checked the production build. I use these checks to verify behavior, while visual feedback and deployment decisions remain my responsibility. The Git history records the development steps and co-author disclosures. The assessment's chat-history submission should use the original exports or share links in `prompts/`.
