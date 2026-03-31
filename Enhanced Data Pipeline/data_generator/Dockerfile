FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . /app/

# Create output directory
RUN mkdir -p /app/data/raw

CMD ["python", "generate_traffic_data.py"]
