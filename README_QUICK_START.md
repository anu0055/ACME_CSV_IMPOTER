# Acme CSV Importer - Quick Start Guide

A production-ready Python backend for importing large CSV files (500K+ records) with real-time progress tracking.

## 🚀 Quick Setup (5 Minutes)

### Prerequisites
- Python 3.11+
- PostgreSQL 14+
- Redis
- Git

---

## 📥 Installation Steps

### 1. Clone the Repository
```bash
git clone https://github.com/yourusername/acme-csv-importer.git
cd acme-csv-importer
```

### 2. Setup Python Virtual Environment

**Windows:**
```bash
python -m venv myenv
myenv\Scripts\activate
```

**Linux/macOS:**
```bash
python3 -m venv myenv
source myenv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```

Edit `.env` with your database credentials:
```env
SECRET_KEY=your-generated-secret-key-here
DATABASE_URL=postgresql+asyncpg://postgres:YOUR_PASSWORD@localhost:5432/acme_db
REDIS_URL=redis://localhost:6379/0
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/1
```

### 5. Install Redis

**Windows:**
- Download: https://github.com/microsoftarchive/redis/releases
- Run installer and ensure Redis service is running

**Linux/macOS:**
```bash
# macOS
brew install redis && brew services start redis

# Linux
sudo apt-get install redis-server && sudo systemctl start redis-server
```

Verify: `redis-cli ping` (should return `PONG`)

### 6. Setup PostgreSQL

**Create database** (using PgAdmin4 or command line):
```bash
psql -U postgres -c "CREATE DATABASE acme_db WITH OWNER postgres ENCODING 'UTF8';"
```

### 7. Generate SECRET_KEY
```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```
Copy the output to `.env` as `SECRET_KEY`

---

## ▶️ Running the Project

Open **2 separate terminals** and run:

### Terminal 1: Start FastAPI
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Terminal 2: Start Celery Worker
```bash
# Windows:
celery -A app.tasks.celery_app.celery_app worker --loglevel=info --pool=solo

# Linux/macOS:
celery -A app.tasks.celery_app.celery_app worker --loglevel=info
```

---

## 🧪 Test the Application

### 8.1 Open the Upload UI
```
http://localhost:8000/static/index.html
```
Upload a CSV file and watch real-time progress!

### 8.2 Test API Documentation
```
http://localhost:8000/api/docs
```
Interactive Swagger UI for testing all endpoints.

### 8.3 Test Product Management
```
http://localhost:8000/static/products.html
```
View, create, update, delete, and filter products.

### 8.4 Test Webhook Configuration
```
http://localhost:8000/static/webhooks.html
```
Configure and test webhooks for event notifications.

---

## 📊 Sample CSV File

Create `products.csv`:
```csv
sku,name,description
SKU-001,Product 1,Description for product 1
SKU-002,Product 2,Description for product 2
SKU-003,Product 3,Description for product 3
```

Upload via UI or API.

---

## 🐛 Troubleshooting

| Issue | Solution |
|-------|----------|
| Redis connection error | Run `redis-cli ping` - should return `PONG` |
| PostgreSQL connection error | Check credentials in `.env`, verify database exists |
| Port 8000 in use | Kill process: `netstat -ano \| findstr :8000` then `taskkill /PID <PID> /F` |
| Module not found | Activate venv: `myenv\Scripts\activate` |

---

## 📈 Performance

- **500K CSV import**: ~60 seconds
- **API response time**: < 200ms
- **Test coverage**: 85%+
- **Concurrent users**: 100+

---

## 📝 Project Structure

```
acme-csv-importer/
├── app/
│   ├── main.py              # FastAPI app
│   ├── models.py            # Database models
│   ├── schemas.py           # Data validation
│   ├── api/                 # Endpoints
│   ├── tasks/               # Celery tasks
│   └── utils/               # Utilities
├── static/                  # Frontend UI
├── tests/                   # Test suite
├── .env.example             # Config template
└── requirements.txt         # Dependencies
```

---

## 📚 API Endpoints

| Method | Endpoint | Purpose |
|--------|----------|---------|
| POST | `/api/upload` | Upload CSV file |
| GET | `/api/progress/{task_id}` | Track progress (SSE) |
| GET | `/api/products` | List products |
| POST | `/api/products` | Create product |
| PUT | `/api/products/{id}` | Update product |
| DELETE | `/api/products/{id}` | Delete product |
| DELETE | `/api/products` | Bulk delete |
| GET/POST/DELETE | `/api/webhooks` | Manage webhooks |

---

## 🔧 Useful Commands

```bash
# Check Redis
redis-cli ping

# Check PostgreSQL
psql -U postgres -l

# Run tests
pytest --cov=app

# Purge Celery tasks
celery -A app.tasks.celery_app.celery_app purge

# View active tasks
celery -A app.tasks.celery_app.celery_app inspect active
```

---

**Ready to go! 🎉**

Start with Terminal 1 & 2 commands, then visit: `http://localhost:8000/static/index.html`