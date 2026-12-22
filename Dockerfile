FROM python:3.12-slim

WORKDIR /app

# Dependencies first, so this layer is cached when only the code changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY ./src .

EXPOSE 5000

CMD ["python", "app.py"]
