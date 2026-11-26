FROM apify/actor-python:3.11

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . ./

# Build-time import verification (catches any SDK dependency issue at build time)
RUN python -c "from apify import Actor; from src.main import run_pipeline; print('APIFY_IMPORT_OK')"

CMD ["python", "-m", "src.main"]
