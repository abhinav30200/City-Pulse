FROM eclipse-temurin:21-jre-jammy

# Java is pre-installed in this image — no slow apt download needed
ENV JAVA_HOME=/opt/java/openjdk
ENV PATH="${JAVA_HOME}/bin:${PATH}"

# Install Python
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 python3-pip python3-venv wget procps \
    && ln -sf /usr/bin/python3 /usr/bin/python \
    && rm -rf /var/lib/apt/lists/*

RUN pip3 install --no-cache-dir \
    pyspark==3.5.0 \
    boto3 \
    pandas \
    numpy \
    scikit-learn \
    psycopg2-binary \
    py4j

# Download Kafka connector JARs for Spark Streaming
RUN mkdir -p /opt/spark/jars && \
    wget -q https://repo1.maven.org/maven2/org/apache/spark/spark-sql-kafka-0-10_2.12/3.5.0/spark-sql-kafka-0-10_2.12-3.5.0.jar \
    -P /opt/spark/jars/ && \
    wget -q https://repo1.maven.org/maven2/org/apache/kafka/kafka-clients/3.5.0/kafka-clients-3.5.0.jar \
    -P /opt/spark/jars/ && \
    wget -q https://repo1.maven.org/maven2/org/apache/spark/spark-token-provider-kafka-0-10_2.12/3.5.0/spark-token-provider-kafka-0-10_2.12-3.5.0.jar \
    -P /opt/spark/jars/ && \
    wget -q https://repo1.maven.org/maven2/org/apache/commons/commons-pool2/2.11.1/commons-pool2-2.11.1.jar \
    -P /opt/spark/jars/ && \
    wget -q https://repo1.maven.org/maven2/org/postgresql/postgresql/42.5.1/postgresql-42.5.1.jar \
    -P /opt/spark/jars/

# Create staging directories
RUN mkdir -p /tmp/citypulse_staging /tmp/citypulse_checkpoints

WORKDIR /opt/spark_jobs

COPY . /opt/spark_jobs/

ENV SPARK_JARS_DIR=/opt/spark/jars

CMD spark-submit \
    --master "local[*]" \
    --jars "$(echo ${SPARK_JARS_DIR}/*.jar | tr ' ' ',')" \
    --driver-memory 4g \
    --conf "spark.executor.memory=2g" \
    --conf "spark.sql.streaming.forceDeleteTempCheckpointLocation=true" \
    /opt/spark_jobs/spark_streaming_pipeline.py
