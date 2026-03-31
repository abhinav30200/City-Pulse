"""
CityPulse ML Module - Prediction Service
Loads the trained Random Forest model and provides predictions.
Used by the Flask API to serve real-time congestion predictions.
"""

import os
import pickle
import logging
import numpy as np

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)

MODEL_DIR = os.getenv("MODEL_DIR", "/app/models")
MODEL_PATH = os.path.join(MODEL_DIR, "congestion_rf_model.pkl")
ENCODER_PATH = os.path.join(MODEL_DIR, "label_encoder.pkl")

FEATURE_COLUMNS = ["velocity", "time_headway", "acceleration", "space_headway"]


class CongestionPredictor:
    """Loads and serves the trained congestion prediction model."""

    def __init__(self, model_path=MODEL_PATH, encoder_path=ENCODER_PATH):
        self.model = None
        self.label_encoder = None
        self.model_path = model_path
        self.encoder_path = encoder_path
        self._load_model()

    def _load_model(self):
        """Load the trained model and label encoder from disk."""
        try:
            with open(self.model_path, "rb") as f:
                self.model = pickle.load(f)
            with open(self.encoder_path, "rb") as f:
                self.label_encoder = pickle.load(f)
            logging.info(f"✅ Model loaded from {self.model_path}")
            logging.info(f"   Classes: {list(self.label_encoder.classes_)}")
        except FileNotFoundError:
            logging.warning(f"Model not found at {self.model_path}. Prediction unavailable.")
            self.model = None
            self.label_encoder = None

    def is_ready(self):
        """Check if model is loaded and ready for prediction."""
        return self.model is not None and self.label_encoder is not None

    def predict(self, data):
        """
        Predict congestion level for a single record or batch.

        Args:
            data: dict or list of dicts with keys:
                  velocity, time_headway, acceleration, space_headway

        Returns:
            list of dicts with: predicted_label, confidence, probabilities
        """
        if not self.is_ready():
            raise RuntimeError("Model not loaded. Run train_model.py first.")

        # Handle single record
        if isinstance(data, dict):
            data = [data]

        # Extract features in correct order
        features = []
        for record in data:
            row = [
                float(record.get("velocity", 0.0)),
                float(record.get("time_headway", 0.0)),
                float(record.get("acceleration", 0.0)),
                float(record.get("space_headway", 0.0)),
            ]
            features.append(row)

        X = np.array(features)

        # Predict
        predictions = self.model.predict(X)
        probabilities = self.model.predict_proba(X)

        # Format results
        results = []
        for i, (pred, probs) in enumerate(zip(predictions, probabilities)):
            label = self.label_encoder.inverse_transform([pred])[0]
            confidence = float(np.max(probs))

            prob_dict = {}
            for cls_idx, cls_name in enumerate(self.label_encoder.classes_):
                prob_dict[cls_name] = float(probs[cls_idx])

            results.append({
                "predicted_label": label,
                "confidence": round(confidence, 4),
                "probabilities": prob_dict,
            })

        return results

    def get_feature_importances(self):
        """Return feature importance scores."""
        if not self.is_ready():
            return {}

        importances = self.model.feature_importances_
        return dict(zip(FEATURE_COLUMNS, [round(float(x), 4) for x in importances]))


# Singleton instance for the API
_predictor = None


def get_predictor():
    """Get or create the singleton predictor instance."""
    global _predictor
    if _predictor is None:
        _predictor = CongestionPredictor()
    return _predictor


if __name__ == "__main__":
    # Quick test
    predictor = CongestionPredictor()

    if predictor.is_ready():
        test_data = [
            {"velocity": 95.0, "time_headway": 15.0, "acceleration": 1.5, "space_headway": 80.0},
            {"velocity": 25.0, "time_headway": 1.5, "acceleration": -3.0, "space_headway": 5.0},
            {"velocity": 55.0, "time_headway": 5.0, "acceleration": 0.5, "space_headway": 30.0},
        ]
        results = predictor.predict(test_data)
        for i, (inp, res) in enumerate(zip(test_data, results)):
            print(f"\nRecord {i+1}: velocity={inp['velocity']}")
            print(f"  → Prediction: {res['predicted_label']} (confidence: {res['confidence']:.2%})")
            print(f"  → Probabilities: {res['probabilities']}")

        print(f"\nFeature Importances: {predictor.get_feature_importances()}")
    else:
        print("Model not available. Run train_model.py first.")
