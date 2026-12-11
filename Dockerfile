FROM apache/airflow:2.10.5-python3.11

ARG AIRFLOW_VERSION=2.10.5
ARG PYTHON_VERSION=3.11

USER airflow
COPY requirements.txt /tmp/requirements.txt
# Constraint resmi Airflow menjaga versi pandas/numpy dkk tetap kompatibel.
RUN pip install --no-cache-dir -r /tmp/requirements.txt \
    --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-${PYTHON_VERSION}.txt"

# Kode, SQL, dan data dipasang sebagai volume oleh docker-compose.yml
ENV PYTHONPATH=/opt/airflow
