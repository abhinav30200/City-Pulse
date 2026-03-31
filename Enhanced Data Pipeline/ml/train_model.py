"""
CityPulse ML Module - Random Forest Congestion Classifier
- Trains a Random Forest with n_estimators=100
- Features: velocity, time_headway, acceleration, space_headway
- Target: congestion_label (Low/Medium/High from KMeans)
- Reads labeled data from PostgreSQL warehouse
- Saves model to /app/models/congestion_rf_model.pkl
"""

import os
import sys
import time
import logging
import pickle
import numpy as np
import pandas as pd
import psycopg2
from sqlalchemy import create_engine
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    accuracy_score, f1_score, classification_report,
    confusion_matrix
)
from sklearn.preprocessing import LabelEncoder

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
METADATA_PATH = os.path.join(MODEL_DIR, "model_metadata.json")

# ML Parameters (CityPulse spec)
N_ESTIMATORS = int(os.getenv("N_ESTIMATORS", 100))
TEST_SIZE = float(os.getenv("TEST_SIZE", 0.2))
RANDOM_STATE = 42
MIN_SAMPLES = int(os.getenv("MIN_SAMPLES", 100))

# Feature columns (CityPulse paper: velocity is most important, >50%)
FEATURE_COLUMNS = ["velocity", "time_headway", "acceleration", "space_headway"]
TARGET_COLUMN = "congestion_label"

# Retry config for database connection
MAX_RETRIES = int(os.getenv("MAX_RETRIES", 10))
RETRY_DELAY = int(os.getenv("RETRY_DELAY", 10))


def get_db_engine():
    """Create SQLAlchemy engine with retry logic."""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            engine = create_engine(
                f"postgresql://{PG_USER}:{PG_PASSWORD}@{PG_HOST}:{PG_PORT}/{PG_DB}"
            )
            # Test connection
            with engine.connect() as conn:
                conn.execute("SELECT 1")
            logging.info(f"✅ Connected to PostgreSQL: {PG_HOST}:{PG_PORT}/{PG_DB}")
            return engine
        except Exception as e:
            logging.warning(
                f"DB connection attempt {attempt}/{MAX_RETRIES} failed: {e}. "
                f"Retrying in {RETRY_DELAY}s..."
            )
            time.sleep(RETRY_DELAY)

    raise ConnectionError(f"Failed to connect to PostgreSQL after {MAX_RETRIES} attempts")


def fetch_training_data(engine):
    """Fetch labeled traffic data from warehouse for training."""
    query = """
    SELECT velocity, acceleration, space_headway, time_headway, congestion_label
    FROM traffic_warehouse
    WHERE congestion_label IS NOT NULL
      AND congestion_label IN ('Low', 'Medium', 'High')
      AND velocity IS NOT NULL
      AND acceleration IS NOT NULL
    ORDER BY RANDOM()
    LIMIT 500000
    """
    logging.info("Fetching training data from PostgreSQL warehouse...")
    df = pd.read_sql(query, engine)
    logging.info(f"Fetched {len(df):,} labeled records")
    return df


def train_model(df):
    """
    Train Random Forest classifier per CityPulse specification.
    Returns: model, label_encoder, metrics dict
    """
    logging.info("=" * 60)
    logging.info("  Training Random Forest Congestion Classifier")
    logging.info("=" * 60)

    # Encode labels
    le = LabelEncoder()
    df["label_encoded"] = le.fit_transform(df[TARGET_COLUMN])
    logging.info(f"Label classes: {list(le.classes_)}")
    logging.info(f"Label distribution:\n{df[TARGET_COLUMN].value_counts().to_string()}")

    # Prepare features
    X = df[FEATURE_COLUMNS].values
    y = df["label_encoded"].values

    # Split
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=TEST_SIZE, random_state=RANDOM_STATE, stratify=y
    )
    logging.info(f"Train set: {len(X_train):,} | Test set: {len(X_test):,}")

    # Train Random Forest (CityPulse spec: n_estimators=100)
    logging.info(f"Training RandomForestClassifier(n_estimators={N_ESTIMATORS})...")
    start_time = time.time()

    model = RandomForestClassifier(
        n_estimators=N_ESTIMATORS,
        random_state=RANDOM_STATE,
        n_jobs=-1,                  # Use all CPU cores
        max_depth=20,
        min_samples_split=5,
        min_samples_leaf=2,
        class_weight="balanced",    # Handle class imbalance
    )
    model.fit(X_train, y_train)

    train_time = time.time() - start_time
    logging.info(f"Training completed in {train_time:.2f}s")

    # Evaluate
    y_pred = model.predict(X_test)
    accuracy = accuracy_score(y_test, y_pred)
    f1_macro = f1_score(y_test, y_pred, average="macro")
    f1_weighted = f1_score(y_test, y_pred, average="weighted")

    logging.info(f"\n{'='*60}")
    logging.info(f"  Model Performance")
    logging.info(f"{'='*60}")
    logging.info(f"  Accuracy:     {accuracy:.4f}")
    logging.info(f"  F1 (macro):   {f1_macro:.4f}")
    logging.info(f"  F1 (weighted): {f1_weighted:.4f}")

    # Classification report
    report = classification_report(y_test, y_pred, target_names=le.classes_)
    logging.info(f"\nClassification Report:\n{report}")

    # Feature importance (CityPulse: velocity should be >50%)
    importances = model.feature_importances_
    logging.info(f"\n{'='*60}")
    logging.info(f"  Feature Importances")
    logging.info(f"{'='*60}")
    for feat, imp in sorted(zip(FEATURE_COLUMNS, importances), key=lambda x: -x[1]):
        bar = "█" * int(imp * 50)
        logging.info(f"  {feat:20s}: {imp:.4f} ({imp*100:.1f}%) {bar}")

    velocity_importance = importances[FEATURE_COLUMNS.index("velocity")]
    if velocity_importance > 0.50:
        logging.info(f"  ✅ Velocity importance ({velocity_importance:.1%}) exceeds 50% (CityPulse spec)")
    else:
        logging.info(f"  ⚠️  Velocity importance ({velocity_importance:.1%}) below 50% target")

    # Confusion matrix
    cm = confusion_matrix(y_test, y_pred)
    logging.info(f"\nConfusion Matrix:\n{cm}")

    metrics = {
        "accuracy": float(accuracy),
        "f1_macro": float(f1_macro),
        "f1_weighted": float(f1_weighted),
        "feature_importances": dict(zip(FEATURE_COLUMNS, [float(x) for x in importances])),
        "training_time_sec": float(train_time),
        "n_estimators": N_ESTIMATORS,
        "train_samples": len(X_train),
        "test_samples": len(X_test),
        "classes": list(le.classes_),
    }

    return model, le, metrics


def save_model(model, le, metrics):
    """Save trained model, label encoder, and metadata."""
    os.makedirs(MODEL_DIR, exist_ok=True)

    # Save model
    with open(MODEL_PATH, "wb") as f:
        pickle.dump(model, f)
    logging.info(f"✅ Model saved: {MODEL_PATH}")

    # Save label encoder
    with open(ENCODER_PATH, "wb") as f:
        pickle.dump(le, f)
    logging.info(f"✅ Label encoder saved: {ENCODER_PATH}")

    # Save metadata
    import json
    with open(METADATA_PATH, "w") as f:
        json.dump(metrics, f, indent=2)
    logging.info(f"✅ Metadata saved: {METADATA_PATH}")


def main():
    """Main training pipeline."""
    logging.info("CityPulse ML Training Pipeline Starting...")

    # Connect to DB
    engine = get_db_engine()

    # Fetch data
    df = fetch_training_data(engine)

    if len(df) < MIN_SAMPLES:
        logging.warning(
            f"Insufficient data: {len(df)} records (minimum: {MIN_SAMPLES}). "
            f"Waiting for more data from the streaming pipeline..."
        )
        # Retry loop - wait for data
        for attempt in range(30):
            time.sleep(30)
            df = fetch_training_data(engine)
            if len(df) >= MIN_SAMPLES:
                break
            logging.info(f"Data check {attempt+1}/30: {len(df)} records (need {MIN_SAMPLES})")

    if len(df) < MIN_SAMPLES:
        logging.error(f"Not enough data after waiting. Got {len(df)}, need {MIN_SAMPLES}")
        sys.exit(1)

    # Train
    model, le, metrics = train_model(df)

    # Save
    save_model(model, le, metrics)

    logging.info("=" * 60)
    logging.info("  CityPulse ML Training Pipeline Complete!")
    logging.info("=" * 60)


if __name__ == "__main__":
    main()
