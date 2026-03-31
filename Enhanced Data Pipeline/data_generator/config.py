"""
CityPulse Traffic Data Generator - Configuration
Defines city zones, roads, weather patterns, and generation parameters.
"""

import os

# ─── Generation Parameters ────────────────────────────────────────────────────
TOTAL_RECORDS = int(os.getenv("TOTAL_RECORDS", 100_000))  # Default 100K, scale to 11M
RECORDS_PER_FILE = int(os.getenv("RECORDS_PER_FILE", 100_000))
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "/app/data/raw")

# ─── City Zones with GPS Bounding Boxes ───────────────────────────────────────
# Each zone: (name, min_lat, max_lat, min_lon, max_lon)
CITY_ZONES = [
    {"city": "MetroCity-North", "min_lat": 40.780, "max_lat": 40.820, "min_lon": -73.980, "max_lon": -73.940},
    {"city": "MetroCity-South", "min_lat": 40.700, "max_lat": 40.740, "min_lon": -74.020, "max_lon": -73.970},
    {"city": "MetroCity-East",  "min_lat": 40.740, "max_lat": 40.780, "min_lon": -73.950, "max_lon": -73.900},
    {"city": "MetroCity-West",  "min_lat": 40.740, "max_lat": 40.780, "min_lon": -74.050, "max_lon": -74.000},
    {"city": "MetroCity-Central", "min_lat": 40.750, "max_lat": 40.770, "min_lon": -73.990, "max_lon": -73.960},
]

# ─── Road Network ─────────────────────────────────────────────────────────────
ROAD_NAMES = [
    "Highway-101", "Interstate-280", "Expressway-44", "Boulevard-Central",
    "Main-Street", "Park-Avenue", "River-Road", "Oak-Drive",
    "Elm-Street", "Broadway", "Sunset-Blvd", "Harbor-Freeway",
    "Lake-Shore-Drive", "King-Street", "Queen-Boulevard",
]

# ─── Section IDs per Road ─────────────────────────────────────────────────────
SECTIONS_PER_ROAD = 10  # Each road has 10 sections (S1-S10)

# ─── Lane Configuration ──────────────────────────────────────────────────────
LANES_PER_SECTION = 4  # Each section has 4 lanes (L1-L4)

# ─── Weather Patterns ─────────────────────────────────────────────────────────
WEATHER_CONDITIONS = [
    {"condition": "Clear",   "weight": 0.40, "velocity_factor": 1.00},
    {"condition": "Cloudy",  "weight": 0.20, "velocity_factor": 0.95},
    {"condition": "Rain",    "weight": 0.20, "velocity_factor": 0.75},
    {"condition": "Fog",     "weight": 0.10, "velocity_factor": 0.65},
    {"condition": "Snow",    "weight": 0.05, "velocity_factor": 0.50},
    {"condition": "Storm",   "weight": 0.05, "velocity_factor": 0.40},
]

# ─── Vehicle Telemetry Ranges ─────────────────────────────────────────────────
VELOCITY_RANGE = (0.0, 130.0)       # km/h
ACCELERATION_RANGE = (-8.0, 6.0)    # m/s² (braking to acceleration)
SPACE_HEADWAY_RANGE = (0.5, 150.0)  # meters between vehicles
TIME_HEADWAY_RANGE = (0.3, 30.0)    # seconds between vehicles

# ─── Traffic Congestion Profiles ──────────────────────────────────────────────
# Controls the distribution of generated traffic patterns
CONGESTION_PROFILES = {
    "free_flow":    {"velocity": (80, 130),  "acceleration": (-2, 3),   "space_hw": (50, 150), "time_hw": (5, 30),  "weight": 0.35},
    "moderate":     {"velocity": (30, 80),   "acceleration": (-4, 2),   "space_hw": (15, 50),  "time_hw": (2, 8),   "weight": 0.40},
    "congested":    {"velocity": (0, 30),    "acceleration": (-8, 1),   "space_hw": (0.5, 15), "time_hw": (0.3, 3), "weight": 0.25},
}

# ─── Missing Data Simulation ─────────────────────────────────────────────────
# Percentage of records with intentionally missing values (to test cleaning)
MISSING_DATA_RATE = 0.05  # 5% of records will have some null fields

# ─── Vehicle ID Range ─────────────────────────────────────────────────────────
VEHICLE_ID_RANGE = (10000, 99999)
