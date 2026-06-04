# Phase 1 — Data Tracking Layer
**AgriMarket Recommendation Feature**
Author: AJEICHEK ABEL NISSI | CT23A010

## What this phase builds

A lightweight event-tracking service that records user interactions on
Agromarket.cm. This data feeds the recommendation model in Phase 2.

## Files

| File | Purpose |
|---|---|
| `db/schema.sql` | SQL tables: products, events, recommendation cache |
| `api/app.py` | Flask API — receives events from the browser |
| `api/agri-tracker.js` | JS snippet to inject into Agromarket's HTML |
| `api/requirements.txt` | Python dependencies |
| `api/Dockerfile` | Container definition |
| `tests/test_tracking_api.py` | Pytest unit tests |

## Setup (local development)

```bash
# 1. Create .env file
cp .env.example .env
# Edit .env with your DB credentials

# 2. Apply database schema
mysql -u root -p agromarket < db/schema.sql

# 3. Install dependencies
pip install -r api/requirements.txt

# 4. Run the server
cd api
python app.py
# Server starts on http://localhost:5001

# 5. Run tests
pytest tests/ -v
```

## Setup (Docker)

```bash
cd api
docker build -t agrimarket-tracker .
docker run -d \
  -p 5001:5001 \
  -e DB_HOST=your-db-host \
  -e DB_USER=your-db-user \
  -e DB_PASSWORD=your-password \
  -e DB_NAME=agromarket \
  agrimarket-tracker
```

## Inject the tracker into Agromarket

Add this ONE line to the Agromarket site's HTML, just before `</body>`:

```html
<script src="https://your-server.com/static/agri-tracker.js"></script>
```

The script automatically:
- Detects whether the user is on a homepage, category, or product page
- Fires the appropriate event to your API
- Logs product clicks
- Uses `sendBeacon` for reliability (even works on page unload)

## API endpoints

| Method | URL | Purpose |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/api/v1/events` | Log a single event |
| POST | `/api/v1/events/batch` | Log multiple events at once |
| GET | `/api/v1/events/summary` | Debug: count events by type |

## Next step → Phase 2

Once you have at least a few days of event data (or use the synthetic
data generator in Phase 2), proceed to build the recommendation model.
