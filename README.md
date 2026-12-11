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
