"""
CityPulse Flask Backend API
Serves congestion predictions and dashboard analytics.

Endpoints:
  GET  /api/congestion/summary    — Distribution of Low/Medium/High
  GET  /api/congestion/by-lane    — Avg velocity & vehicle count per lane
  GET  /api/congestion/by-road    — Congestion levels per road+city
  POST /api/predict               — Real-time prediction for new data
  GET  /api/metrics               — Pipeline throughput/latency stats
  GET  /api/health                — Health check
"""

import os
import sys
import json
import time
import logging
import pickle
import numpy as np
import psycopg2
from psycopg2.extras import RealDictCursor
from flask import Flask, request, jsonify
from flask_cors import CORS

# ─── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)

# ─── Configuration ────────────────────────────────────────────────────────────
PG_HOST = os.getenv("PG_HOST", "postgres")
PG_PORT = os.getenv("PG_PORT", "5432")
PG_DB = os.getenv("PG_DB", "citypulse_warehouse")
PG_USER = os.getenv("PG_USER", "citypulse")
PG_PASSWORD = os.getenv("PG_PASSWORD", "citypulse_pass")

MODEL_DIR = os.getenv("MODEL_DIR", "/app/models")
MODEL_PATH = os.path.join(MODEL_DIR, "congestion_rf_model.pkl")
ENCODER_PATH = os.path.join(MODEL_DIR, "label_encoder.pkl")

FEATURE_COLUMNS = ["velocity", "time_headway", "acceleration", "space_headway"]

# ─── Flask App ────────────────────────────────────────────────────────────────
app = Flask(__name__)
CORS(app)  # Allow React frontend to call API

# ─── ML Model Loading ────────────────────────────────────────────────────────
model = None
label_encoder = None


def load_model():
    """Load the trained ML model on startup."""
    global model, label_encoder
    try:
        with open(MODEL_PATH, "rb") as f:
            model = pickle.load(f)
        with open(ENCODER_PATH, "rb") as f:
            label_encoder = pickle.load(f)
        logging.info(f"✅ Model loaded: {MODEL_PATH}")
    except FileNotFoundError:
        logging.warning("Model not found. Prediction endpoint will use fallback logic.")
        model = None
        label_encoder = None


def get_db_connection():
    """Create a new database connection."""
    return psycopg2.connect(
        host=PG_HOST,
        port=PG_PORT,
        dbname=PG_DB,
        user=PG_USER,
        password=PG_PASSWORD,
        cursor_factory=RealDictCursor,
    )


# ═══════════════════════════════════════════════════════════════════════════════
# API ENDPOINTS
# ═══════════════════════════════════════════════════════════════════════════════

@app.route("/api/health", methods=["GET"])
def health_check():
    """Health check endpoint."""
    db_status = "healthy"
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT 1")
        conn.close()
    except Exception:
        db_status = "unhealthy"

    return jsonify({
        "status": "running",
        "database": db_status,
        "model_loaded": model is not None,
        "timestamp": time.time(),
    })


@app.route("/api/congestion/summary", methods=["GET"])
def congestion_summary():
    """
    GET /api/congestion/summary
    Returns the distribution of traffic congestion levels.
    """
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("""
            SELECT 
                congestion_label,
                COUNT(*) as record_count,
                ROUND(AVG(velocity)::numeric, 2) as avg_velocity,
                ROUND(AVG(acceleration)::numeric, 2) as avg_acceleration,
                ROUND(AVG(space_headway)::numeric, 2) as avg_space_headway,
                ROUND(AVG(time_headway)::numeric, 2) as avg_time_headway
            FROM traffic_warehouse
            WHERE congestion_label IS NOT NULL
            GROUP BY congestion_label
            ORDER BY congestion_label
        """)
        rows = cur.fetchall()
        conn.close()

        # Calculate total for percentages
        total = sum(r["record_count"] for r in rows)
        result = []
        for row in rows:
            result.append({
                "label": row["congestion_label"],
                "count": row["record_count"],
                "percentage": round(row["record_count"] / total * 100, 1) if total > 0 else 0,
                "avg_velocity": float(row["avg_velocity"]) if row["avg_velocity"] else 0,
                "avg_acceleration": float(row["avg_acceleration"]) if row["avg_acceleration"] else 0,
                "avg_space_headway": float(row["avg_space_headway"]) if row["avg_space_headway"] else 0,
                "avg_time_headway": float(row["avg_time_headway"]) if row["avg_time_headway"] else 0,
            })

        return jsonify({
            "status": "success",
            "total_records": total,
            "data": result,
        })

    except Exception as e:
        logging.error(f"Error in congestion_summary: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/congestion/by-lane", methods=["GET"])
def congestion_by_lane():
    """
    GET /api/congestion/by-lane
    Returns average velocity and vehicle count per lane.
    """
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("""
            SELECT 
                lane_id,
                COUNT(*) as vehicle_count,
                ROUND(AVG(velocity)::numeric, 2) as avg_velocity,
                ROUND(AVG(acceleration)::numeric, 2) as avg_acceleration,
                ROUND(AVG(space_headway)::numeric, 2) as avg_space_headway
            FROM traffic_warehouse
            WHERE lane_id > 0
            GROUP BY lane_id
            ORDER BY lane_id
        """)
        rows = cur.fetchall()
        conn.close()

        result = []
        for row in rows:
            result.append({
                "lane_id": row["lane_id"],
                "vehicle_count": row["vehicle_count"],
                "avg_velocity": float(row["avg_velocity"]) if row["avg_velocity"] else 0,
                "avg_acceleration": float(row["avg_acceleration"]) if row["avg_acceleration"] else 0,
                "avg_space_headway": float(row["avg_space_headway"]) if row["avg_space_headway"] else 0,
            })

        return jsonify({
            "status": "success",
            "data": result,
        })

    except Exception as e:
        logging.error(f"Error in congestion_by_lane: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/congestion/by-road", methods=["GET"])
def congestion_by_road():
    """
    GET /api/congestion/by-road
    Returns congestion levels alongside city and road names.
    """
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("""
            SELECT 
                road_name,
                city,
                congestion_label,
                COUNT(*) as record_count,
                ROUND(AVG(velocity)::numeric, 2) as avg_velocity
            FROM traffic_warehouse
            WHERE congestion_label IS NOT NULL
            GROUP BY road_name, city, congestion_label
            ORDER BY road_name, city
        """)
        rows = cur.fetchall()
        conn.close()

        # Group by road
        roads = {}
        for row in rows:
            key = f"{row['road_name']}|{row['city']}"
            if key not in roads:
                roads[key] = {
                    "road_name": row["road_name"],
                    "city": row["city"],
                    "congestion_levels": {},
                    "total_records": 0,
                }
            roads[key]["congestion_levels"][row["congestion_label"]] = {
                "count": row["record_count"],
                "avg_velocity": float(row["avg_velocity"]) if row["avg_velocity"] else 0,
            }
            roads[key]["total_records"] += row["record_count"]

        # Determine dominant congestion level per road
        result = []
        for road_data in roads.values():
            levels = road_data["congestion_levels"]
            dominant = max(levels.keys(), key=lambda k: levels[k]["count"]) if levels else "Unknown"
            road_data["dominant_congestion"] = dominant
            result.append(road_data)

        return jsonify({
            "status": "success",
            "data": result,
        })

    except Exception as e:
        logging.error(f"Error in congestion_by_road: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/predict", methods=["POST"])
def predict_congestion():
    """
    POST /api/predict
    Real-time congestion prediction for new traffic data.
    Body: { "velocity": 45.5, "acceleration": -1.2,
            "space_headway": 12.0, "time_headway": 2.5 }
    OR: [ { ... }, { ... } ] for batch prediction
    """
    try:
        data = request.get_json()
        if data is None:
            return jsonify({"status": "error", "message": "No JSON body provided"}), 400

        # Handle single or batch
        if isinstance(data, dict):
            records = [data]
        elif isinstance(data, list):
            records = data
        else:
            return jsonify({"status": "error", "message": "Invalid input format"}), 400

        if model is None or label_encoder is None:
            # Fallback: rule-based prediction
            results = []
            for record in records:
                velocity = float(record.get("velocity", 0))
                if velocity > 70:
                    label = "Low"
                elif velocity > 30:
                    label = "Medium"
                else:
                    label = "High"
                results.append({
                    "predicted_label": label,
                    "confidence": 0.6,
                    "method": "rule_based_fallback",
                })
            return jsonify({"status": "success", "predictions": results})

        # ML model prediction
        features = []
        for record in records:
            row = [
                float(record.get("velocity", 0.0)),
                float(record.get("time_headway", 0.0)),
                float(record.get("acceleration", 0.0)),
                float(record.get("space_headway", 0.0)),
            ]
            features.append(row)

        X = np.array(features)
        predictions = model.predict(X)
        probabilities = model.predict_proba(X)

        results = []
        for pred, probs in zip(predictions, probabilities):
            label = label_encoder.inverse_transform([pred])[0]
            confidence = float(np.max(probs))
            prob_dict = {
                cls: float(probs[i])
                for i, cls in enumerate(label_encoder.classes_)
            }
            results.append({
                "predicted_label": label,
                "confidence": round(confidence, 4),
                "probabilities": prob_dict,
                "method": "random_forest",
            })

        return jsonify({"status": "success", "predictions": results})

    except Exception as e:
        logging.error(f"Error in predict: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/api/metrics", methods=["GET"])
def pipeline_metrics():
    """
    GET /api/metrics
    Returns pipeline performance metrics.
    """
    try:
        conn = get_db_connection()
        cur = conn.cursor()

        # Total records in warehouse
        cur.execute("SELECT COUNT(*) as total FROM traffic_warehouse")
        total = cur.fetchone()["total"]

        # Records per congestion level
        cur.execute("""
            SELECT congestion_label, COUNT(*) as cnt
            FROM traffic_warehouse
            WHERE congestion_label IS NOT NULL
            GROUP BY congestion_label
        """)
        label_counts = {row["congestion_label"]: row["cnt"] for row in cur.fetchall()}

        # Recent pipeline metrics
        cur.execute("""
            SELECT metric_name, 
                   ROUND(AVG(metric_value)::numeric, 2) as avg_value,
                   ROUND(MAX(metric_value)::numeric, 2) as max_value
            FROM pipeline_metrics
            GROUP BY metric_name
        """)
        perf_metrics = {
            row["metric_name"]: {
                "avg": float(row["avg_value"]) if row["avg_value"] else 0,
                "max": float(row["max_value"]) if row["max_value"] else 0,
            }
            for row in cur.fetchall()
        }

        conn.close()

        # Feature importances from model
        feature_importances = {}
        if model is not None:
            importances = model.feature_importances_
            feature_importances = dict(
                zip(FEATURE_COLUMNS, [round(float(x), 4) for x in importances])
            )

        return jsonify({
            "status": "success",
            "total_warehouse_records": total,
            "congestion_distribution": label_counts,
            "pipeline_performance": perf_metrics,
            "model_feature_importances": feature_importances,
            "model_loaded": model is not None,
        })

    except Exception as e:
        logging.error(f"Error in metrics: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    load_model()
    port = int(os.getenv("FLASK_PORT", 5000))
    logging.info(f"Starting CityPulse API on port {port}")
    app.run(host="0.0.0.0", port=port, debug=False)
