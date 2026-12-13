# Runs the ORIGINAL program, unmodified, so its output can be used as the answer key.
# Source: https://github.com/department-of-general-services/priority-vendor-aging-report (MIT licence),
# fetched at a fixed commit, with the library versions its requirements.txt pins.
FROM python:3.9-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends git g++ unixodbc-dev faketime && rm -rf /var/lib/apt/lists/*
ENV INSTALL_ON_LINUX=1
RUN pip install --no-cache-dir pandas==1.3.2 numpy==1.22.1 sqlalchemy==1.4.25 dynaconf==3.1.4 O365==2.0.15 \
    selenium==3.141.0 xlwings==0.24.9 openpyxl==3.0.7 pyodbc==4.0.32 more-itertools==8.11.0 typer==0.4.1 \
    XlsxWriter==3.0.2 pymysql==1.1.1 "urllib3<2"
RUN git clone -q https://github.com/department-of-general-services/priority-vendor-aging-report /legacy \
    && cd /legacy && git checkout -q 7c88c92865c06b4757749f5ced24a9e3a4fe5986
ENV PYTHONPATH=/legacy/app/src
WORKDIR /legacy/app
