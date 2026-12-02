import os
import json
import time
import logging
from psycopg2.extras import execute_batch
from etl.db import get_connection

# Inisialisasi folder logs dan konfigurasi logger
log_dir = os.path.join(os.path.dirname(__file__), '..', 'logs')
os.makedirs(log_dir, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.path.join(log_dir, "extract.log")),
        logging.StreamHandler()
    ]
)

def extract_data():
    # 1. Baca daftar tabel dan kolom dari tables_config.json (hindari SELECT *)
    config_path = os.path.join(os.path.dirname(__file__), '..', 'config', 'tables_config.json')
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"File konfigurasi tidak ditemukan di {config_path}")

    with open(config_path, 'r') as f:
        tables_to_extract = json.load(f)

    # 2. Buka koneksi ke oltp_db dan staging_db
    conn_oltp = get_connection(os.getenv('DB_NAME_OLTP', 'oltp_db'))
    conn_staging = get_connection(os.getenv('DB_NAME_STAGING', 'staging_db'))

    try:
        cur_oltp = conn_oltp.cursor()
        cur_staging = conn_staging.cursor()

        logging.info("=== Memulai Ekstraksi: oltp_db -> staging_db (schema oltp) ===")

        for table, columns in tables_to_extract.items():
            start_time = time.time()
            cols_str = ", ".join(columns)

            # Ekstrak data spesifik kolom tanpa SELECT *
            cur_oltp.execute(f"SELECT {cols_str} FROM {table};")
            rows = cur_oltp.fetchall()
            rows_extracted = len(rows)

            # Kosongkan tabel tujuan di skema oltp staging_db
            cur_staging.execute(f"TRUNCATE TABLE oltp.{table};")

            # Batch insert data mentah
            placeholders = ", ".join(["%s"] * len(columns))
            query_insert = f"INSERT INTO oltp.{table} ({cols_str}) VALUES ({placeholders});"
            execute_batch(cur_staging, query_insert, rows)
            conn_staging.commit()

            # Periksa jumlah baris yang berhasil dimuat
            cur_staging.execute(f"SELECT COUNT(*) FROM oltp.{table};")
            rows_loaded = cur_staging.fetchone()[0]

            duration = round(time.time() - start_time, 4)

            # Catat log metrik
            logging.info(
                f"Tabel: {table:<15} | Diekstrak: {rows_extracted:<3} | "
                f"Dimuat: {rows_loaded:<3} | Durasi: {duration}s"
            )

            # Validasi kesamaan jumlah baris
            if rows_extracted != rows_loaded:
                error_msg = f"Perbedaan data pada tabel '{table}': {rows_extracted} sumber vs {rows_loaded} staging"
                logging.error(error_msg)
                raise ValueError(error_msg)

        logging.info("=== Ekstraksi Step 5b Berhasil Selesai ===")

    except Exception as e:
        conn_staging.rollback()
        logging.error(f"Ekstraksi gagal: {str(e)}")
        raise e
    finally:
        cur_oltp.close()
        cur_staging.close()
        conn_oltp.close()
        conn_staging.close()

if __name__ == '__main__':
    extract_data()