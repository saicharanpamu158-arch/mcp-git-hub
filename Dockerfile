
# 1. Use Python as the base image
FROM python:3.12-slim

# 2. Set working directory inside container
WORKDIR /app

# 3. Copy dependencies file
COPY requirements.txt .

# 4. Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# 5. Copy application files
COPY project_backend.py .
COPY models.py .
COPY server.py .

# 6. Expose backend port
EXPOSE 8000

# 7. Start FastAPI using Uvicorn
CMD ["uvicorn", "project_backend:app", "--host", "0.0.0.0", "--port", "8000"]
