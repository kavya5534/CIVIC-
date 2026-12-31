# CIVIC CONNECT — Smart Civic Issue Reporting and Resolution Platform

CIVIC CONNECT helps citizens report everyday public and municipal problems, routes each report to the responsible municipal department, and lets authorized officials track progress. The College Department, university, and industry roles have been removed.

## Roles

- **Citizen** — register, submit a complaint, attach photo/video evidence, capture GPS coordinates or enter a location, track status, and leave feedback after resolution.
- **Municipal Department** — view complaints assigned to its department, update status, and add a resolution evidence URL.
- **Municipal Commissioner** — view all complaints, reassign departments, monitor overdue/escalated issues, and escalate complaints.
- **Admin** — view all complaints, manage/monitor user accounts, and update statuses or assignments.

## Ten complaint categories and automatic routing

| Category | Default responsible department |
|---|---|
| Garbage Management | Solid Waste Management |
| Road Problems | Roads and Infrastructure |
| Drainage Problems | Stormwater and Drainage |
| Water Supply Issues | Water Supply |
| Street Light Problems | Street Lighting |
| Footpath and Pedestrian Safety | Roads and Infrastructure |
| Stray Animal Management | Animal Welfare |
| Traffic and Road Safety | Traffic and Road Safety |
| Public Space and Encroachment | Public Space and Encroachment |
| Public Sanitation | Public Health and Sanitation |

Each category has the requested subcategories. The backend validates both category and subcategory.

## Requirements

- Node.js 20.19+ or 22.12+
- Python 3.10+

## Run the frontend

Open a terminal in the project root:

```bash
npm install
npm run dev
```

Open the local Vite URL shown in the terminal (normally `http://localhost:5173`).

## Run the backend

Open a second terminal:

```bash
cd backend
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --port 8000
```

macOS/Linux:

```bash
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

The local backend uses SQLite by default and creates `civic_connect.db` automatically. API health check: `http://localhost:8000/api/health`. Interactive API docs: `http://localhost:8000/docs`.

## Demo accounts

All demo accounts are seeded on first backend start. Change these credentials before any public deployment.

| Role | Email | Password |
|---|---|---|
| Citizen | `citizen@demo.com` | `Demo@123` |
| Admin | `admin@civicconnect.org` | `Admin@123` |
| Municipal Commissioner | `authority@demo.com` | `Demo@123` |

Municipal Department accounts (all use password `Dept@123`):

| Department | Login email |
|---|---|
| Solid Waste Management | `solidwastemanagement@civicconnect.org` |
| Roads and Infrastructure | `roadsandinfrastructure@civicconnect.org` |
| Stormwater and Drainage | `stormwateranddrainage@civicconnect.org` |
| Water Supply | `watersupply@civicconnect.org` |
| Street Lighting | `streetlighting@civicconnect.org` |
| Animal Welfare | `animalwelfare@civicconnect.org` |
| Traffic and Road Safety | `trafficandroadsafety@civicconnect.org` |
| Public Space and Encroachment | `publicspaceandencroachment@civicconnect.org` |
| Public Health and Sanitation | `publichealthandsanitation@civicconnect.org` |

## Important deployment notes

1. Set a long random `SECRET_KEY` in `backend/.env`.
2. Configure `DATABASE_URL` for a production database and `CORS_ORIGINS` for your deployed frontend URL.
3. Replace all demo passwords and do not expose seeded demo credentials on a public deployment.
4. GPS requires the browser's permission and a secure context (HTTPS) outside localhost.
5. The attachment control stores a small uploaded image/video as a data URL in the database (7 MB UI limit). For production, use managed object storage and a stricter upload policy.
6. Configure real email/SMS/push notifications separately before production; the current version provides in-app status visibility, not external notification delivery.
7. Department assignment is automated by category using the routing table above; Commissioner/Admin can reassign when required.

## Status workflow

`Submitted → Verified → Assigned → In Progress → Resolved`

Authorized officials can also mark a report `Rejected` or `Reopened`. Status changes are recorded in the status history table. Citizens can submit a rating and written feedback after a complaint is resolved.
