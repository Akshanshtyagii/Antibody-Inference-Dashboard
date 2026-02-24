FROM python:3.10-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN addgroup --system app && adduser --system --ingroup app appuser

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Optional: install ANARCI and DeepViscosity runtime when requested.
# Build with: `docker build --build-arg INSTALL_DEEPVISCOSITY=true -t antibody-backend .`
ARG INSTALL_DEEPVISCOSITY=false
RUN if [ "$INSTALL_DEEPVISCOSITY" = "true" ]; then \
            apt-get update && apt-get install -y --no-install-recommends \
                git wget ca-certificates hmmer perl \
                libhdf5-serial-dev \
                && rm -rf /var/lib/apt/lists/* ; \
            pip install --no-cache-dir anarci biopython joblib; \
            # Install TensorFlow CPU and Keras compatible with Python 3.10
            pip install --no-cache-dir tensorflow-cpu==2.11.0 keras==2.11.0; \
        fi

FROM python:3.10-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN addgroup --system app && adduser --system --ingroup app appuser

COPY --from=base /usr/local/lib/python3.10 /usr/local/lib/python3.10
COPY --from=base /usr/local/bin /usr/local/bin

COPY app ./app
COPY uvicorn_app.py .

RUN mkdir -p logs && chown -R appuser:app logs

USER appuser

EXPOSE 8000

CMD ["uvicorn", "uvicorn_app:app", "--host", "0.0.0.0", "--port", "8000"]

