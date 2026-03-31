# 🏙️ CityPulse — Real-Time Urban Traffic Congestion Prediction Pipeline

A containerized, real-time big data pipeline that simulates, processes, and visualizes urban traffic data using Apache Kafka, Apache Spark, ML (Random Forest), Flask, and React — based on the **CityPulse research paper** methodology.

---

## 🏗️ Architecture

```
┌──────────────┐    ┌──────────────┐    ┌──────────────────┐    ┌─────────────┐
│ Data Generator│───▶│ Kafka Producer│───▶│ Spark Streaming  │───▶│  PostgreSQL │
│ (11M records) │    │ (500 batch,  │    │ (Clean + KMeans) │    │  Warehouse  │
│  CSV output   │    │  Snappy)     │    │  Congestion      │    │             │
└──────────────┘    └──────────────┘    │  Labels           │    └──────┬──────┘
                                        └──────────────────┘           │
                    ┌──────────────┐    ┌──────────────────┐           │
                    │ React        │◀───│ Flask API        │◀──────────┘
                    │ Dashboard    │    │ (REST + ML)      │◀── ML Model
                    │ (Port 3000)  │    │ (Port 5000)      │    (Random Forest)
                    └──────────────┘    └──────────────────┘
```

---

## 🧩 Components

| # | Component | Technology | Description |
|---|-----------|-----------|-------------|
| 1 | **Data Generator** | Python | Generates synthetic traffic CSV data (GPS, velocity, lane, weather) |
| 2 | **Kafka Producer** | kafka-python + Snappy | Streams CSV→JSON in 500-record batches with retry logic |
| 3 | **Spark Streaming** | PySpark Structured Streaming | Cleans data + KMeans clustering → congestion labels |
| 4 | **Data Warehouse** | PostgreSQL | Staging table → main warehouse with indexed views |
| 5 | **ML Module** | scikit-learn (Random Forest) | n_estimators=100, velocity >50% feature importance |
| 6 | **Backend API** | Flask + Gunicorn | REST endpoints for predictions + dashboard analytics |
| 7 | **Dashboard** | React + Recharts | Real-time congestion charts, lane metrics, road status |
| 8 | **Orchestration** | Docker Compose | 9 containerized services with health checks |

---

## 🚀 Quick Start

```bash
# Clone & navigate
cd "Enhanced Data Pipeline"

# Start the entire pipeline
docker-compose up --build

# Or start in detached mode
docker-compose up --build -d
```

### Service URLs

| Service | URL |
|---------|-----|
| 🖥️ **Dashboard** | http://localhost:3000 |
| 🔌 **Flask API** | http://localhost:5000 |
| 📊 **MinIO Console** | http://localhost:9001 |

### Pipeline Flow (Automatic)

1. `data-generator` → creates 100K traffic records as CSV
2. `kafka-producer` → streams to `raw-traffic-data` topic (500-record batches, Snappy)
3. `spark` → consumes from Kafka, cleans data, applies KMeans → labels (Low/Medium/High)
4. Data written to `postgres` warehouse
5. `ml-trainer` → trains Random Forest on labeled data → saves model
6. `flask-api` → serves predictions and analytics
7. `frontend` → React dashboard on port 3000

---

## 📡 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/health` | Health check |
| GET | `/api/congestion/summary` | Distribution of Low/Medium/High |
| GET | `/api/congestion/by-lane` | Avg velocity & count per lane |
| GET | `/api/congestion/by-road` | Congestion per road + city |
| POST | `/api/predict` | Real-time congestion prediction |
| GET | `/api/metrics` | Pipeline throughput stats |

### Example Prediction

```bash
curl -X POST http://localhost:5000/api/predict \
  -H "Content-Type: application/json" \
  -d '{"velocity": 25.0, "acceleration": -3.0, "space_headway": 5.0, "time_headway": 1.5}'
```

Response:
```json
{
  "status": "success",
  "predictions": [{
    "predicted_label": "High",
    "confidence": 0.92,
    "probabilities": {"High": 0.92, "Medium": 0.06, "Low": 0.02}
  }]
}
```

---

## 📁 Project Structure

```
Enhanced Data Pipeline/
├── docker-compose.yaml           # Full stack orchestration (9 services)
├── .env                          # Environment configuration
│
├── data_generator/               # Component 1: Traffic Data Simulation
│   ├── config.py                 # City zones, roads, weather config
│   ├── generate_traffic_data.py  # CSV generator (up to 11M records)
│   ├── Dockerfile
│   └── requirements.txt
│
├── kafka/                        # Component 2: Optimized Kafka Producer
│   ├── producer.py               # 500-batch, Snappy, retry logic
│   ├── Dockerfile
│   └── requirements.txt
│
├── spark/                        # Component 3: Spark Streaming + KMeans
│   ├── spark_streaming_pipeline.py
│   ├── spark_batch_pipeline.py   # (legacy batch pipeline)
│   └── Dockerfile
│
├── ml/                           # Component 4: ML Module
│   ├── train_model.py            # Random Forest (n=100)
│   ├── predict.py                # Prediction service
│   ├── models/                   # Saved model artifacts
│   ├── Dockerfile
│   └── requirements.txt
│
├── api/                          # Component 5: Flask Backend
│   ├── app.py                    # REST API (6 endpoints)
│   ├── Dockerfile
│   └── requirements.txt
│
├── frontend/                     # Component 6: React Dashboard
│   ├── public/index.html
│   ├── src/
│   │   ├── App.js                # Main app with auto-refresh
│   │   ├── App.css               # Premium dark theme
│   │   └── components/
│   │       ├── Header.js
│   │       ├── CongestionChart.js
│   │       ├── LaneMetrics.js
│   │       └── RoadStatus.js
│   ├── package.json
│   ├── Dockerfile
│   └── nginx.conf
│
├── scripts/                      # Component 7: Database
│   └── init_warehouse.sql        # Warehouse schema + views
│
├── data/raw/                     # Generated traffic CSV data
└── ...                           # Existing directories (airflow, monitoring, etc.)
```

---

## 🎯 CityPulse Paper Compliance

| Requirement | Status | Implementation |
|-------------|--------|---------------|
| Synthetic traffic data (GPS, velocity, weather) | ✅ | `data_generator/` — 14-column CSV |
| 500-record batched Kafka ingestion | ✅ | `kafka/producer.py` — BATCH_SIZE=500 |
| Snappy compression | ✅ | `compression_type="snappy"` |
| Retry logic with backoff | ✅ | 5 retries, exponential backoff |
| Spark Structured Streaming | ✅ | `spark/spark_streaming_pipeline.py` |
| Missing value cleaning rules | ✅ | velocity→0.0, lane→-1, headway→0.0 |
| KMeans clustering (k=3) | ✅ | Real-time congestion labeling |
| Random Forest (n=100) | ✅ | `ml/train_model.py` |
| Feature: velocity >50% importance | ✅ | Validated in training logs |
| Temp storage + warehouse | ✅ | Parquet staging → PostgreSQL |
| Flask API | ✅ | 6 REST endpoints |
| React Dashboard | ✅ | 4 visualization panels |
| Full Dockerization | ✅ | 9 services, health checks |

---

## ⚡ Performance Targets

| Metric | Target | Notes |
|--------|--------|-------|
| Throughput | ~320K records/min | Chunked ingestion, batched processing |
| Latency | ~3.2s per 100K batch | End-to-end Kafka→Warehouse |
| CPU Usage | 65-75% | Docker resource limits configurable |
| RAM Usage | ~8.2GB / 12GB | Memory-efficient chunked processing |

---

## 🔧 Configuration

Scale data volume via environment variables:

```bash
# Generate 11M records (full CityPulse scale)
TOTAL_RECORDS=11000000 docker-compose up --build

# Smaller test run (10K records)
TOTAL_RECORDS=10000 docker-compose up --build
```

---

**Built for the CityPulse research paper implementation.**
