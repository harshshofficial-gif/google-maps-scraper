# Google Maps Scraper 📍

A highly resilient, containerized asynchronous Google Maps scraper featuring primary SerpApi extraction with a headless Playwright fallback, and premium formatted Excel exports stored in AWS S3 or served locally.

## Features

1. **Dual Scrape Engine**:
   - **Primary Engine**: Uses SerpApi's Google Maps endpoints to fetch clean business listings.
   - **Fallback Engine**: If SerpApi is unconfigured or returns empty, a headless Playwright worker loads Google Maps, completes EU/US cookie consent bypasses, and scrapes the target details.
2. **Asynchronous Architecture**:
   - FastAPI submits jobs to a Celery queue backed by Redis.
   - Streamlit frontend polls the backend for progress and retrieves results once ready.
3. **Formatted Excel Exports**:
   - Leverages Pandas and `openpyxl` to format the generated sheets (styled headers, adjusted columns, clean data borders).
4. **Adaptive Storage**:
   - Uploads to AWS S3 and yields pre-signed URLs.
   - Automatically falls back to shared container volume storage (`/tmp/google_maps_scraper_downloads`) and serves files via FastAPI if AWS configuration is omitted.

---

## Directory Structure

```
google-maps-scraper/
├── frontend/                   # Streamlit UI app
│   ├── app.py                  # Frontend entry point
│   ├── requirements.txt        # Frontend Python requirements
│   └── Dockerfile.frontend     # Docker image configuration for frontend
│
├── backend/                    # FastAPI Server & Celery Workers
│   ├── app/
│   │   ├── main.py             # FastAPI entry point
│   │   ├── api/
│   │   │   └── routes.py       # API endpoints (POST /scrape, GET /status, GET /download)
│   │   ├── core/
│   │   │   └── config.py       # Environment configurations
│   │   ├── worker/
│   │   │   ├── celery_app.py   # Celery configuration
│   │   │   └── tasks.py        # Async tasks logic
│   │   └── scraper/
│   │       ├── fallback.py     # SerpApi & Playwright scraping controllers
│   │       └── parser.py       # Pandas and openpyxl styling code
│   │
│   ├── Dockerfile.api          # Image for FastAPI Server
│   ├── Dockerfile.worker       # Playwright base image for Celery workers
│   └── requirements.txt        # Backend dependencies
│
├── .env.example                # Template for environment settings
├── docker-compose.yml          # Container configuration for local development
└── README.md                   # Setup documentation
```

---

## Local Quickstart

### 1. Prerequisites
- Docker & Docker Compose installed on your system.

### 2. Configure Environment
Clone the `.env.example` template into a new `.env` file in the root directory:
```bash
cp .env.example .env
```
Fill out the variables inside `.env` with your credentials:
- **`SERPAPI_API_KEY`**: (Optional) Sign up at [SerpApi](https://serpapi.com) and get an API key.
- **AWS Credentials**: (Optional) Provide AWS credentials and S3 bucket if you want to store results in the cloud.
- **`PROXY_SERVER`**: (Optional) Add your residential proxy credentials (`http://username:password@ip:port`) for Playwright bypass.

### 3. Spin up the Containers
In the root directory, run:
```bash
docker-compose up --build
```
This command builds and starts the following services:
- **Redis (`ports: 6379`)**: Manages the message broker queue.
- **FastAPI API Server (`ports: 8000`)**: Accessible at `http://localhost:8000`. You can inspect the Swagger docs at `http://localhost:8000/docs`.
- **Celery Worker**: Listens for incoming scraper tasks, launching Google Maps chromium sessions when fallback triggers.
- **Streamlit Web UI (`ports: 8501`)**: Accessible at `http://localhost:8501`.

### 4. Run the Scraper
- Open `http://localhost:8501` in your browser.
- Enter a company name or local map search phrase (e.g., "Software Companies in Seattle").
- Click **Search & Extract**.
- Watch the progress bar updates and click **Download Excel Sheet** when the extraction completes.
