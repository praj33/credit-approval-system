# Credit Approval System

## Overview
Backend service for credit approval using historical customer and loan data. Provides APIs for registration, eligibility checks, loan creation, and loan retrieval. Background workers ingest Excel data. No frontend included.

## Architecture
- Django + DRF API service for request handling
- PostgreSQL as system of record
- Redis as Celery broker/result backend
- Celery workers for Excel ingestion
- Docker Compose orchestrates services

## Tech Stack
- Django 4+
- Django REST Framework
- PostgreSQL (psycopg2)
- Redis
- Celery
- pandas + openpyxl
- Docker + docker-compose

## Folder Structure
```
credit_system/
├─ config/
│  ├─ settings.py
│  ├─ urls.py
│  ├─ celery.py
├─ loans/
│  ├─ models.py
│  ├─ views.py
│  ├─ serializers.py
│  ├─ services/
│  └─ tasks.py
├─ data/
│  ├─ customer_data.xlsx
│  └─ loan_data.xlsx
├─ manage.py
├─ Dockerfile
├─ docker-compose.yml
├─ wait-for-db.sh
```

## Setup Instructions (Docker)
```bash
docker-compose up --build
```

## Environment Variables
Create `.env` in `credit_system/`:
```dotenv
DEBUG=True
SECRET_KEY=change-me
ALLOWED_HOSTS=localhost,127.0.0.1

POSTGRES_DB=credit_db
POSTGRES_USER=credit_user
POSTGRES_PASSWORD=credit_password
POSTGRES_HOST=db
POSTGRES_PORT=5432

CELERY_BROKER_URL=redis://redis:6379/0
CELERY_RESULT_BACKEND=redis://redis:6379/0

CUSTOMER_EXCEL_PATH=data/customer_data.xlsx
LOAN_EXCEL_PATH=data/loan_data.xlsx
```

## Running Migrations
```bash
docker-compose exec web python manage.py migrate
```

## Data Ingestion Using Celery
```bash
docker-compose exec web python manage.py shell -c "from loans.tasks import ingest_customers_from_excel, ingest_loans_from_excel; ingest_customers_from_excel.delay(); ingest_loans_from_excel.delay()"
```

## API Endpoints
| Method | Endpoint | Description |
|---|---|---|
| POST | `/register` | Register customer and compute approved limit |
| POST | `/check-eligibility` | Evaluate loan eligibility and interest slab |
| POST | `/create-loan` | Create loan if eligible |
| GET | `/view-loan/<loan_id>` | Fetch loan details with customer info |
| GET | `/view-loans/<customer_id>` | Fetch active loans for a customer |

## Business Rules Implemented
- Approved limit: round(36 × monthly income) to nearest lakh
- Credit score uses on-time EMI ratio, loan count, current-year activity, and total loan volume
- If current loan amount exceeds approved limit, score = 0
- Reject if total EMIs exceed 50% of monthly income
- Interest slabs: >50 approve, 30–50 min 12%, 10–30 min 16%, ≤10 reject

## Error Handling & Validations
- Serializer-based input validation with 400 responses
- 404 responses for missing customer/loan resources
- Atomic transactions for loan creation
- Safe defaults and type conversions during ingestion

## Design Decisions
- Service layer for eligibility, EMI, and approval calculations
- Celery for asynchronous ingestion and decoupled processing
- Docker for deterministic builds and local parity
- PostgreSQL sequence sync after ingestion to avoid PK conflicts

## Assumptions
- Docker Desktop is installed and running
- Excel files exist under `credit_system/data/`
- Service-to-service DNS via docker-compose network

## Future Improvements
- Authentication and role-based access control
- Rate limiting and abuse protection
- Observability: structured logging, metrics, tracing
- CI pipeline with linting, tests, and static analysis
- Pagination and filtering for list endpoints
