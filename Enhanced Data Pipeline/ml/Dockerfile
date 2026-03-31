FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . /app/

# Create model output directory
RUN mkdir -p /app/models

CMD ["python", "train_model.py"]
