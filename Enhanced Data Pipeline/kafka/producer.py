"""
CityPulse Optimized Kafka Producer
- Reads generated CSV traffic data and streams to Kafka as JSON
- Batch size: 500 records (CityPulse spec)
- Snappy compression
- Retry logic with exponential backoff
- Message flushing after each batch
"""

import os
import csv
import json
import time
import glob
import logging
from kafka import KafkaProducer, KafkaAdminClient
from kafka.admin import NewTopic
from kafka.errors import KafkaError, NoBrokersAvailable

# ─── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)

# ─── Configuration ────────────────────────────────────────────────────────────
KAFKA_BROKER = os.getenv("KAFKA_BROKER", "kafka:9092")
KAFKA_TOPIC = os.getenv("KAFKA_TOPIC", "raw-traffic-data")
BATCH_SIZE = int(os.getenv("BATCH_SIZE", 500))       # CityPulse: 500 records per batch
MAX_RETRIES = int(os.getenv("MAX_RETRIES", 5))
RETRY_BACKOFF_BASE = float(os.getenv("RETRY_BACKOFF_BASE", 1.0))  # seconds
DATA_DIR = os.getenv("DATA_DIR", "/app/data/raw")
NUM_PARTITIONS = int(os.getenv("NUM_PARTITIONS", 6))
FLUSH_TIMEOUT = int(os.getenv("FLUSH_TIMEOUT", 30))


def create_producer_with_retry():
    """Create Kafka producer with retry logic and Snappy compression."""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            producer = KafkaProducer(
                bootstrap_servers=[KAFKA_BROKER],
                value_serializer=lambda v: json.dumps(v).encode("utf-8"),
                key_serializer=lambda k: k.encode("utf-8") if k else None,
                acks="all",                          # Wait for all replicas
                compression_type="snappy",           # CityPulse: Snappy compression
                retries=MAX_RETRIES,                 # Kafka-level retries
                retry_backoff_ms=500,                # Backoff between retries
                batch_size=32768,                    # 32KB batch buffer
                linger_ms=50,                        # Wait 50ms to batch messages
                buffer_memory=67108864,              # 64MB buffer
                max_in_flight_requests_per_connection=5,
                request_timeout_ms=30000,
            )
            logging.info(f"✅ Kafka producer connected to {KAFKA_BROKER}")
            return producer
        except NoBrokersAvailable as e:
            wait = RETRY_BACKOFF_BASE * (2 ** (attempt - 1))
            logging.warning(
                f"Broker not available (attempt {attempt}/{MAX_RETRIES}). "
                f"Retrying in {wait:.1f}s..."
            )
            time.sleep(wait)

    raise ConnectionError(f"Failed to connect to Kafka after {MAX_RETRIES} attempts")


def create_topic():
    """Create the Kafka topic if it doesn't exist."""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            admin = KafkaAdminClient(bootstrap_servers=KAFKA_BROKER)
            existing = admin.list_topics()
            if KAFKA_TOPIC not in existing:
                topic = NewTopic(
                    name=KAFKA_TOPIC,
                    num_partitions=NUM_PARTITIONS,
                    replication_factor=1
                )
                admin.create_topics([topic])
                logging.info(f"✅ Created Kafka topic: {KAFKA_TOPIC} ({NUM_PARTITIONS} partitions)")
            else:
                logging.info(f"Topic '{KAFKA_TOPIC}' already exists")
            admin.close()
            return
        except Exception as e:
            wait = RETRY_BACKOFF_BASE * (2 ** (attempt - 1))
            logging.warning(f"Topic creation attempt {attempt}/{MAX_RETRIES} failed: {e}. Retrying in {wait:.1f}s...")
            time.sleep(wait)

    logging.error(f"Failed to create topic after {MAX_RETRIES} attempts")


def send_batch_with_retry(producer, batch, batch_num):
    """Send a batch of records with retry logic and exponential backoff."""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            futures = []
            for record in batch:
                # Use lane_id + section_id as partition key for locality
                key = f"{record.get('road_name', 'unknown')}_{record.get('section_id', '0')}"
                future = producer.send(KAFKA_TOPIC, key=key, value=record)
                futures.append(future)

            # Flush after each batch (CityPulse requirement)
            producer.flush(timeout=FLUSH_TIMEOUT)

            # Verify all sends completed
            for future in futures:
                future.get(timeout=10)

            return True

        except KafkaError as e:
            wait = RETRY_BACKOFF_BASE * (2 ** (attempt - 1))
            logging.warning(
                f"Batch {batch_num} send failed (attempt {attempt}/{MAX_RETRIES}): {e}. "
                f"Retrying in {wait:.1f}s..."
            )
            time.sleep(wait)

    logging.error(f"Batch {batch_num} failed after {MAX_RETRIES} attempts. Skipping.")
    return False


def parse_csv_record(row):
    """Convert a CSV row dict to a properly typed JSON record."""
    record = {}
    for key, value in row.items():
        if value == "" or value is None:
            record[key] = None
        elif key in ("velocity", "acceleration", "space_headway", "time_headway", "gps_lat", "gps_lon"):
            try:
                record[key] = float(value)
            except (ValueError, TypeError):
                record[key] = None
        elif key in ("lane_id", "section_id", "vehicle_id"):
            try:
                record[key] = int(value)
            except (ValueError, TypeError):
                record[key] = None
        else:
            record[key] = value
    return record


def stream_csv_files():
    """Main producer loop: read CSV files and stream to Kafka in 500-record batches."""
    # Wait for data files to be available
    logging.info(f"Looking for CSV files in {DATA_DIR}...")
    wait_count = 0
    while True:
        csv_files = sorted(glob.glob(os.path.join(DATA_DIR, "traffic_data_*.csv")))
        if csv_files:
            break
        wait_count += 1
        if wait_count % 10 == 0:
            logging.info(f"Waiting for CSV files in {DATA_DIR}... ({wait_count}s)")
        time.sleep(1)

    logging.info(f"Found {len(csv_files)} CSV files to process")

    # Create topic and producer
    create_topic()
    producer = create_producer_with_retry()

    total_sent = 0
    total_batches = 0
    failed_batches = 0
    start_time = time.time()

    try:
        for csv_file in csv_files:
            logging.info(f"📄 Processing: {os.path.basename(csv_file)}")
            batch = []

            with open(csv_file, "r") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    record = parse_csv_record(row)
                    batch.append(record)

                    # Send when batch reaches 500 records
                    if len(batch) >= BATCH_SIZE:
                        total_batches += 1
                        success = send_batch_with_retry(producer, batch, total_batches)
                        if success:
                            total_sent += len(batch)
                        else:
                            failed_batches += 1
                        batch.clear()

                        # Log progress every 10 batches
                        if total_batches % 10 == 0:
                            elapsed = time.time() - start_time
                            rate = total_sent / elapsed if elapsed > 0 else 0
                            logging.info(
                                f"Progress: {total_sent:,} records sent | "
                                f"{total_batches} batches | "
                                f"Rate: {rate:,.0f} records/sec | "
                                f"Failed: {failed_batches}"
                            )

            # Send remaining records in incomplete batch
            if batch:
                total_batches += 1
                success = send_batch_with_retry(producer, batch, total_batches)
                if success:
                    total_sent += len(batch)
                else:
                    failed_batches += 1
                batch.clear()

    except KeyboardInterrupt:
        logging.warning("Producer stopped by user")
    finally:
        producer.flush(timeout=FLUSH_TIMEOUT)
        producer.close()

        elapsed = time.time() - start_time
        logging.info("=" * 60)
        logging.info("CityPulse Kafka Producer Summary")
        logging.info("=" * 60)
        logging.info(f"  Total records sent:  {total_sent:,}")
        logging.info(f"  Total batches:       {total_batches}")
        logging.info(f"  Failed batches:      {failed_batches}")
        logging.info(f"  Batch size:          {BATCH_SIZE}")
        logging.info(f"  Compression:         Snappy")
        logging.info(f"  Elapsed time:        {elapsed:.1f}s")
        logging.info(f"  Throughput:          {total_sent/elapsed:,.0f} records/sec")
        logging.info("=" * 60)


if __name__ == "__main__":
    stream_csv_files()
