FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# Run as a normal user, so a break-in does not get root rights.
RUN useradd --create-home app && mkdir storage && chown app storage
USER app
CMD ["python", "-m", "uvicorn", "api.main:app", "--host", "0.0.0.0"]
