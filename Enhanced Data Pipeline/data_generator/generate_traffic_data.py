"""
CityPulse Traffic Data Generator
Generates synthetic urban traffic data in CSV format.
Simulates vehicle telemetry, GPS coordinates, weather patterns,
lane/section IDs, velocity, and acceleration for up to 11M records.
"""

import os
import csv
import random
import time
import uuid
import logging
import numpy as np
from datetime import datetime, timedelta
from config import (
    TOTAL_RECORDS, RECORDS_PER_FILE, OUTPUT_DIR,
    CITY_ZONES, ROAD_NAMES, SECTIONS_PER_ROAD, LANES_PER_SECTION,
    WEATHER_CONDITIONS, CONGESTION_PROFILES, MISSING_DATA_RATE,
    VEHICLE_ID_RANGE
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)

# CSV Column Headers
HEADERS = [
    "record_id", "vehicle_id", "timestamp",
    "gps_lat", "gps_lon",
    "velocity", "acceleration",
    "lane_id", "section_id",
    "space_headway", "time_headway",
    "weather", "road_name", "city"
]


def pick_weather():
    """Select a weather condition based on weighted distribution."""
    conditions = [w["condition"] for w in WEATHER_CONDITIONS]
    weights = [w["weight"] for w in WEATHER_CONDITIONS]
    return random.choices(conditions, weights=weights, k=1)[0]


def get_weather_factor(condition):
    """Get the velocity factor for a weather condition."""
    for w in WEATHER_CONDITIONS:
        if w["condition"] == condition:
            return w["velocity_factor"]
    return 1.0


def pick_congestion_profile():
    """Pick a congestion profile based on weighted distribution."""
    profiles = list(CONGESTION_PROFILES.keys())
    weights = [CONGESTION_PROFILES[p]["weight"] for p in profiles]
    return random.choices(profiles, weights=weights, k=1)[0]


def generate_record(base_timestamp):
    """Generate a single traffic data record."""
    # Pick city zone
    zone = random.choice(CITY_ZONES)

    # Pick road and section
    road = random.choice(ROAD_NAMES)
    section_id = random.randint(1, SECTIONS_PER_ROAD)
    lane_id = random.randint(1, LANES_PER_SECTION)

    # Pick weather and congestion profile
    weather = pick_weather()
    weather_factor = get_weather_factor(weather)
    profile_name = pick_congestion_profile()
    profile = CONGESTION_PROFILES[profile_name]

    # Generate GPS coordinates within the city zone
    gps_lat = round(random.uniform(zone["min_lat"], zone["max_lat"]), 6)
    gps_lon = round(random.uniform(zone["min_lon"], zone["max_lon"]), 6)

    # Generate vehicle telemetry based on congestion profile + weather
    velocity = round(random.uniform(*profile["velocity"]) * weather_factor, 2)
    acceleration = round(random.uniform(*profile["acceleration"]), 2)
    space_headway = round(random.uniform(*profile["space_hw"]), 2)
    time_headway = round(random.uniform(*profile["time_hw"]), 2)

    # Vehicle ID
    vehicle_id = random.randint(*VEHICLE_ID_RANGE)

    # Timestamp with slight random offset
    ts_offset = random.uniform(0, 60)  # within 60s window
    record_ts = base_timestamp + timedelta(seconds=ts_offset)

    record = {
        "record_id": str(uuid.uuid4())[:12],
        "vehicle_id": vehicle_id,
        "timestamp": record_ts.strftime("%Y-%m-%d %H:%M:%S"),
        "gps_lat": gps_lat,
        "gps_lon": gps_lon,
        "velocity": velocity,
        "acceleration": acceleration,
        "lane_id": lane_id,
        "section_id": section_id,
        "space_headway": space_headway,
        "time_headway": time_headway,
        "weather": weather,
        "road_name": road,
        "city": zone["city"],
    }

    # Simulate missing data (5% rate)
    if random.random() < MISSING_DATA_RATE:
        field_to_null = random.choice([
            "velocity", "acceleration", "lane_id",
            "section_id", "space_headway", "time_headway"
        ])
        record[field_to_null] = ""

    return record


def generate_dataset():
    """Generate the full traffic dataset in chunked CSV files."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    total_generated = 0
    file_index = 0
    base_timestamp = datetime(2025, 1, 1, 6, 0, 0)  # Start at 6 AM

    logging.info(f"Starting CityPulse traffic data generation: {TOTAL_RECORDS:,} records")
    logging.info(f"Output directory: {OUTPUT_DIR}")

    start_time = time.time()

    while total_generated < TOTAL_RECORDS:
        file_index += 1
        records_in_file = min(RECORDS_PER_FILE, TOTAL_RECORDS - total_generated)
        filename = os.path.join(OUTPUT_DIR, f"traffic_data_{file_index:04d}.csv")

        logging.info(f"Generating file {file_index}: {filename} ({records_in_file:,} records)")

        with open(filename, "w", newline="") as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=HEADERS)
            writer.writeheader()

            # Generate in chunks of 10K for memory efficiency
            chunk_size = 10_000
            for chunk_start in range(0, records_in_file, chunk_size):
                chunk_end = min(chunk_start + chunk_size, records_in_file)
                records = []
                for _ in range(chunk_end - chunk_start):
                    record = generate_record(base_timestamp)
                    records.append(record)

                writer.writerows(records)

                # Advance timestamp by 1 minute per chunk
                base_timestamp += timedelta(minutes=1)

            total_generated += records_in_file

        elapsed = time.time() - start_time
        rate = total_generated / elapsed if elapsed > 0 else 0
        logging.info(
            f"Progress: {total_generated:,}/{TOTAL_RECORDS:,} records "
            f"({total_generated/TOTAL_RECORDS*100:.1f}%) | "
            f"Rate: {rate:,.0f} records/sec"
        )

    elapsed = time.time() - start_time
    logging.info(f"✅ Generation complete: {total_generated:,} records in {elapsed:.1f}s")
    logging.info(f"   Files: {file_index} CSV files in {OUTPUT_DIR}")
    logging.info(f"   Rate: {total_generated/elapsed:,.0f} records/sec")


if __name__ == "__main__":
    generate_dataset()
