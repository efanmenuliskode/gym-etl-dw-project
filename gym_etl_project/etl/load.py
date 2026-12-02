import os
import logging
from psycopg2.extras import execute_batch
from etl.db import get_connection

log_dir = os.path.join(os.path.dirname(__file__), "..", "logs")
os.makedirs(log_dir, exist_ok=True)

logger = logging.getLogger("etl.load")
if not logger.handlers:
    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
    fh = logging.FileHandler(os.path.join(log_dir, "load.log"))
    fh.setFormatter(fmt)
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(fh)
    logger.addHandler(sh)


def load_data() -> dict[str, int]:
    """
    Step 7: Load data from staging_db (dw schema) into dw_db.
    Strategy: Full reload inside a single transaction, preserving surrogate keys.
    Dependency order:
      - Delete: fact_gym_revenue -> dim_date, dim_member, dim_item
      - Insert: dim_date, dim_member, dim_item -> fact_gym_revenue
    """
    conn_staging = get_connection(os.getenv("DB_NAME_STAGING", "staging_db"))
    conn_dw = get_connection(os.getenv("DB_NAME_DW", "dw_db"))
    counts = {}

    table_configs = [
        (
            "dim_date",
            "date_key, full_date, day, month, month_name, quarter, year, day_of_week, is_weekend",
            9,
            None,
        ),
        (
            "dim_member",
            "member_key, member_id, member_name, zip_code",
            4,
            ("dim_member_member_key_seq", "member_key"),
        ),
        (
            "dim_item",
            "item_key, item_type, source_id, item_name, unit_price",
            5,
            ("dim_item_item_key_seq", "item_key"),
        ),
        (
            "fact_gym_revenue",
            "revenue_id, date_key, member_key, item_key, quantity, total_amount",
            6,
            ("fact_gym_revenue_revenue_id_seq", "revenue_id"),
        ),
    ]

    try:
        with conn_staging.cursor() as cur_stg, conn_dw.cursor() as cur_dw:
            logger.info("=== Memulai Loading: staging_db.dw -> dw_db (Full Reload) ===")

            # Delete in reverse dependency order (facts first, then dimensions)
            cur_dw.execute("DELETE FROM fact_gym_revenue;")
            cur_dw.execute("DELETE FROM dim_date;")
            cur_dw.execute("DELETE FROM dim_member;")
            cur_dw.execute("DELETE FROM dim_item;")

            # Insert in dependency order (dimensions first, then facts)
            for table, cols, num_cols, seq_info in table_configs:
                cur_stg.execute(f"SELECT {cols} FROM dw.{table};")
                rows = cur_stg.fetchall()

                placeholders = ", ".join(["%s"] * num_cols)
                insert_sql = f"INSERT INTO {table} ({cols}) VALUES ({placeholders});"
                execute_batch(cur_dw, insert_sql, rows)

                if seq_info is not None:
                    seq_name, pk_col = seq_info
                    cur_dw.execute(
                        f"SELECT setval(pg_get_serial_sequence('{table}', '{pk_col}'), "
                        f"COALESCE((SELECT MAX({pk_col}) FROM {table}), 1), true);"
                    )

                counts[table] = len(rows)
                logger.info(f"dw_db.{table} loaded: {len(rows)} rows")

        conn_dw.commit()
        logger.info("=== Loading Step 7 Berhasil Selesai ===")
        return counts
    except Exception as e:
        conn_dw.rollback()
        logger.error(f"Loading gagal (rolled back): {e}")
        raise
    finally:
        conn_staging.close()
        conn_dw.close()


if __name__ == "__main__":
    load_data()
