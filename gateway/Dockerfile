FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY gateway/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Copy gateway API source
COPY gateway/api/ ./api/

# Data directory for users.db (bind-mounted in production)
RUN mkdir -p /app/data

EXPOSE 8001
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8001"]
