# Afterhours test report

Run on December 13, 2026, using Python 3.13.5, Django 6.1.4, Node.js, and Playwright with Microsoft Edge on Windows 11. Backend and browser tests used isolated SQLite databases. Browser authentication email went to a local test mailbox.

| Check | Result | Coverage |
| --- | --- | --- |
| Django API and deployment settings | 91 passed | Registration, JWT authentication, staff permissions, event CRUD and search, inventory validation and concurrency, booking history and cancellation, PostgreSQL and TLS configuration |
| Frontend unit tests | 4 passed | Search query construction, concurrent token refresh, expired sessions, booking payload and error handling |
| Browser workflows | 5 passed | OTP signup and password recovery, event filters and booking controls, booking and cancellation, staff event creation, editing, inventory and deletion, mobile navigation and responsive artwork |
| Frontend lint and production build | Passed | ESLint, TypeScript, and Vite build |
| Django migration check | Passed | No pending model changes |
| Docker Compose config validation | Passed | Compose configuration parses successfully |

Backend application statement coverage was **92%** (647 of 702 statements) on a clean copy of the committed source, excluding tests and migrations. All 91 backend tests passed on that copy. Python emitted three SQLite connection cleanup warnings at the end of the run. The browser tests used local email delivery. A public smoke check confirmed that the Vercel home page and Render health endpoint respond, and the live API requires authentication for event discovery. Full production flows and live Brevo delivery were outside these test results.

## Reproduce locally

Follow the [setup instructions](../README.md) before running these commands. For coverage, run from `backend` in PowerShell.

```powershell
.\venv\Scripts\python.exe -m pip install pytest-cov==7.1.0 coverage==7.18.0
.\venv\Scripts\python.exe -m pytest --cov=accounts --cov=events --cov=bookings --cov=config --cov-report=term-missing
.\venv\Scripts\python.exe -m coverage report --omit='*/test_*.py,*/tests.py,*/migrations/*'
.\venv\Scripts\python.exe manage.py makemigrations --check --dry-run
```

From `frontend` in PowerShell, with Microsoft Edge installed and the backend virtual environment set up, run:

```powershell
npm run lint
npm test
npm run build
$env:E2E_PYTHON = '../backend/venv/Scripts/python.exe'
$env:E2E_PREVIEW = '1'
npm run test:e2e
```
