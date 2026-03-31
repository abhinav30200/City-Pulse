"""
CityPulse Spark Structured Streaming Pipeline
- Consumes traffic data from Kafka topic 'raw-traffic-data'
- Cleans data (fills missing values per CityPulse spec)
- Applies KMeans clustering for unsupervised congestion labeling (Low/Medium/High)
- Writes to temp Parquet staging, then batch-writes to PostgreSQL warehouse
"""

import os
import logging
import json
from pyspark.sql import SparkSession
from pyspark.sql.functions import (
    from_json, col, when, lit, udf, current_timestamp,
    count, avg, coalesce
)
from pyspark.sql.types import (
    StructType, StructField, StringType, IntegerType,
    DoubleType, TimestampType
)
from pyspark.ml.feature import VectorAssembler, StandardScaler
from pyspark.ml.clustering import KMeans
from pyspark.ml import Pipeline

# ─── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)

# ─── Configuration ────────────────────────────────────────────────────────────
KAFKA_BROKER = os.getenv("KAFKA_BROKER", "kafka:9092")
KAFKA_TOPIC = os.getenv("KAFKA_TOPIC", "raw-traffic-data")
CONSUMER_GROUP = os.getenv("CONSUMER_GROUP", "citypulse-spark-consumer")

# PostgreSQL (Data Warehouse)
PG_HOST = os.getenv("PG_HOST", "postgres")
PG_PORT = os.getenv("PG_PORT", "5432")
PG_DB = os.getenv("PG_DB", "citypulse_warehouse")
PG_USER = os.getenv("PG_USER", "citypulse")
PG_PASSWORD = os.getenv("PG_PASSWORD", "citypulse_pass")
PG_URL = f"jdbc:postgresql://{PG_HOST}:{PG_PORT}/{PG_DB}"

# Temp staging path (Parquet)
STAGING_PATH = os.getenv("STAGING_PATH", "/tmp/citypulse_staging")
CHECKPOINT_PATH = os.getenv("CHECKPOINT_PATH", "/tmp/citypulse_checkpoints")

# Batch / processing config
TRIGGER_INTERVAL = os.getenv("TRIGGER_INTERVAL", "10 seconds")
MAX_OFFSETS_PER_TRIGGER = int(os.getenv("MAX_OFFSETS_PER_TRIGGER", 500))

# ─── Schema for incoming Kafka JSON ──────────────────────────────────────────
traffic_schema = StructType([
    StructField("record_id", StringType(), True),
    StructField("vehicle_id", IntegerType(), True),
    StructField("timestamp", StringType(), True),
    StructField("gps_lat", DoubleType(), True),
    StructField("gps_lon", DoubleType(), True),
    StructField("velocity", DoubleType(), True),
    StructField("acceleration", DoubleType(), True),
    StructField("lane_id", IntegerType(), True),
    StructField("section_id", IntegerType(), True),
    StructField("space_headway", DoubleType(), True),
    StructField("time_headway", DoubleType(), True),
    StructField("weather", StringType(), True),
    StructField("road_name", StringType(), True),
    StructField("city", StringType(), True),
])


def clean_traffic_data(df):
    """
    Apply CityPulse data cleaning rules:
    - Missing velocity/acceleration → 0.0
    - Missing lane_id/section_id → -1
    - Missing space_headway/time_headway → 0.0
    """
    df_cleaned = df \
        .withColumn("velocity",
                     coalesce(col("velocity"), lit(0.0))) \
        .withColumn("acceleration",
                     coalesce(col("acceleration"), lit(0.0))) \
        .withColumn("lane_id",
                     coalesce(col("lane_id"), lit(-1)).cast(IntegerType())) \
        .withColumn("section_id",
                     coalesce(col("section_id"), lit(-1)).cast(IntegerType())) \
        .withColumn("space_headway",
                     coalesce(col("space_headway"), lit(0.0))) \
        .withColumn("time_headway",
                     coalesce(col("time_headway"), lit(0.0)))

    return df_cleaned


def apply_kmeans_labels(df):
    """
    Apply KMeans clustering (k=3) on traffic features to generate
    congestion labels: Low (0), Medium (1), High (2).
    Sorts clusters by average velocity so:
      - Highest velocity cluster → Low congestion
      - Lowest velocity cluster → High congestion
    """
    feature_cols = ["velocity", "acceleration", "space_headway", "time_headway"]

    assembler = VectorAssembler(
        inputCols=feature_cols,
        outputCol="features_raw"
    )

    scaler = StandardScaler(
        inputCol="features_raw",
        outputCol="features",
        withStd=True,
        withMean=True
    )

    kmeans = KMeans(
        k=3,
        seed=42,
        featuresCol="features",
        predictionCol="cluster_id",
        maxIter=20
    )

    pipeline = Pipeline(stages=[assembler, scaler, kmeans])

    # Fit the model
    model = pipeline.fit(df)
    df_clustered = model.transform(df)

    # Determine cluster → congestion mapping based on avg velocity per cluster
    cluster_stats = df_clustered.groupBy("cluster_id").agg(
        avg("velocity").alias("avg_velocity")
    ).orderBy("avg_velocity")

    cluster_rows = cluster_stats.collect()

    # Map: lowest avg velocity → High, middle → Medium, highest → Low
    cluster_map = {}
    if len(cluster_rows) >= 3:
        cluster_map[cluster_rows[0]["cluster_id"]] = "High"
        cluster_map[cluster_rows[1]["cluster_id"]] = "Medium"
        cluster_map[cluster_rows[2]["cluster_id"]] = "Low"
    elif len(cluster_rows) == 2:
        cluster_map[cluster_rows[0]["cluster_id"]] = "High"
        cluster_map[cluster_rows[1]["cluster_id"]] = "Low"
    elif len(cluster_rows) == 1:
        cluster_map[cluster_rows[0]["cluster_id"]] = "Medium"

    # Apply the mapping
    df_labeled = df_clustered
    for cid, label in cluster_map.items():
        df_labeled = df_labeled.withColumn(
            "congestion_label",
            when(col("cluster_id") == cid, lit(label))
            .otherwise(col("congestion_label") if "congestion_label" in df_labeled.columns else lit("Unknown"))
        )

    # Build the label column properly using chained when()
    label_expr = lit("Unknown")
    for cid, label in cluster_map.items():
        label_expr = when(col("cluster_id") == cid, lit(label)).otherwise(label_expr)

    df_labeled = df_clustered.withColumn("congestion_label", label_expr)

    # Drop intermediate columns
    df_labeled = df_labeled.drop("features_raw", "features", "cluster_id")

    return df_labeled


def write_to_staging(batch_df, batch_id):
    """Write batch to temporary Parquet staging area."""
    if batch_df.isEmpty():
        logging.info(f"Batch {batch_id}: Empty, skipping")
        return

    record_count = batch_df.count()
    logging.info(f"Batch {batch_id}: Processing {record_count} records")

    try:
        # Step 1: Clean the data
        df_cleaned = clean_traffic_data(batch_df)

        # Step 2: Apply KMeans labeling
        df_labeled = apply_kmeans_labels(df_cleaned)

        # Step 3: Add processing metadata
        df_final = df_labeled.withColumn("processed_at", current_timestamp())

        # Step 4: Write to temp Parquet staging
        staging_batch_path = f"{STAGING_PATH}/batch_{batch_id}"
        df_final.write \
            .mode("overwrite") \
            .parquet(staging_batch_path)

        logging.info(f"Batch {batch_id}: Written {record_count} records to staging")

        # Step 5: Write to PostgreSQL warehouse
        write_to_warehouse(df_final, batch_id)

    except Exception as e:
        logging.error(f"Batch {batch_id}: Processing failed: {str(e)}")
        import traceback
        traceback.print_exc()


def write_to_warehouse(df, batch_id):
    """Write processed data to PostgreSQL data warehouse."""
    try:
        # Select only the warehouse columns (drop ML features vectors etc.)
        warehouse_cols = [
            "record_id", "vehicle_id", "timestamp",
            "gps_lat", "gps_lon",
            "velocity", "acceleration",
            "lane_id", "section_id",
            "space_headway", "time_headway",
            "weather", "road_name", "city",
            "congestion_label", "processed_at"
        ]

        df_warehouse = df.select(*warehouse_cols)

        df_warehouse.write \
            .format("jdbc") \
            .option("url", PG_URL) \
            .option("dbtable", "traffic_warehouse") \
            .option("user", PG_USER) \
            .option("password", PG_PASSWORD) \
            .option("driver", "org.postgresql.Driver") \
            .mode("append") \
            .save()

        logging.info(f"Batch {batch_id}: Written to PostgreSQL warehouse")

    except Exception as e:
        logging.error(f"Batch {batch_id}: Warehouse write failed: {str(e)}")
        # Data is safe in staging, can be retried


def main():
    """
    CityPulse Streaming Pipeline:
    1. Read traffic data from Kafka
    2. Parse JSON → structured DataFrame
    3. Clean missing values (CityPulse rules)
    4. Apply KMeans clustering → congestion labels
    5. Write to staging (Parquet) + warehouse (PostgreSQL)
    """
    logging.info("=" * 60)
    logging.info("  CityPulse Spark Streaming Pipeline")
    logging.info("=" * 60)
    logging.info(f"  Kafka: {KAFKA_BROKER} / {KAFKA_TOPIC}")
    logging.info(f"  PostgreSQL: {PG_HOST}:{PG_PORT}/{PG_DB}")
    logging.info(f"  Staging: {STAGING_PATH}")
    logging.info(f"  Trigger: {TRIGGER_INTERVAL}")
    logging.info("=" * 60)

    try:
        # Initialize Spark
        spark = SparkSession.builder \
            .appName("CityPulse-StreamingETL") \
            .config("spark.sql.streaming.forceDeleteTempCheckpointLocation", "true") \
            .config("spark.sql.adaptive.enabled", "true") \
            .config("spark.serializer", "org.apache.spark.serializer.KryoSerializer") \
            .getOrCreate()

        spark.sparkContext.setLogLevel("WARN")

        logging.info("Spark session initialized successfully")

        # Read from Kafka
        df_raw = spark.readStream \
            .format("kafka") \
            .option("kafka.bootstrap.servers", KAFKA_BROKER) \
            .option("subscribe", KAFKA_TOPIC) \
            .option("startingOffsets", "earliest") \
            .option("maxOffsetsPerTrigger", MAX_OFFSETS_PER_TRIGGER) \
            .option("kafka.group.id", CONSUMER_GROUP) \
            .option("failOnDataLoss", "false") \
            .load()

        # Parse JSON messages
        df_parsed = df_raw \
            .select(
                from_json(
                    col("value").cast("string"),
                    traffic_schema
                ).alias("data")
            ) \
            .select("data.*") \
            .filter(col("record_id").isNotNull())

        # Process each micro-batch
        query = df_parsed.writeStream \
            .foreachBatch(write_to_staging) \
            .trigger(processingTime=TRIGGER_INTERVAL) \
            .option("checkpointLocation", f"{CHECKPOINT_PATH}/streaming") \
            .outputMode("append") \
            .start()

        logging.info("✅ Streaming pipeline started. Waiting for data...")
        query.awaitTermination()

    except Exception as e:
        logging.error(f"Pipeline failed: {str(e)}")
        import traceback
        traceback.print_exc()
    finally:
        try:
            spark.stop()
        except:
            pass


if __name__ == "__main__":
    main()
