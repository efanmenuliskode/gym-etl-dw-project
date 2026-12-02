import os
import json
import logging
from etl.db import get_connection

log_dir = os.path.join(os.path.dirname(__file__), "..", "logs")
os.makedirs(log_dir, exist_ok=True)

logger = logging.getLogger("etl.validate")
if not logger.handlers:
    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
    fh = logging.FileHandler(os.path.join(log_dir, "validate.log"))
    fh.setFormatter(fmt)
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(fh)
    logger.addHandler(sh)


def validate_data() -> bool:
    """
    Step 9: Run reconciliation and data quality checks across oltp_db, staging_db, and dw_db.
    Prints PASS or FAIL for each check and returns True if all pass.
    """
    config_path = os.path.join(os.path.dirname(__file__), "..", "config", "tables_config.json")
    with open(config_path, "r") as f:
        tables = list(json.load(f).keys())

    conn_oltp = get_connection(os.getenv("DB_NAME_OLTP", "oltp_db"))
    conn_stg = get_connection(os.getenv("DB_NAME_STAGING", "staging_db"))
    conn_dw = get_connection(os.getenv("DB_NAME_DW", "dw_db"))

    results = []

    def record(check_name: str, passed: bool, detail: str):
        status = "PASS" if passed else "FAIL"
        msg = f"[{status}] {check_name}: {detail}"
        logger.info(msg)
        results.append((check_name, passed, detail))

    try:
        with conn_oltp.cursor() as cur_oltp, conn_stg.cursor() as cur_stg, conn_dw.cursor() as cur_dw:
            # 1. Row count: OLTP source vs staging.oltp
            oltp_mismatches = []
            for tbl in tables:
                cur_oltp.execute(f"SELECT COUNT(*) FROM {tbl};")
                c_src = cur_oltp.fetchone()[0]
                cur_stg.execute(f"SELECT COUNT(*) FROM oltp.{tbl};")
                c_stg = cur_stg.fetchone()[0]
                if c_src != c_stg:
                    oltp_mismatches.append(f"{tbl} ({c_src} vs {c_stg})")
            record(
                "Row count (OLTP -> Staging OLTP)",
                len(oltp_mismatches) == 0,
                "All tables match" if not oltp_mismatches else f"Mismatches: {', '.join(oltp_mismatches)}",
            )

            # 2. Row count: staging.dw vs dw_db
            dw_tables = ["dim_date", "dim_member", "dim_item", "fact_gym_revenue"]
            dw_mismatches = []
            for tbl in dw_tables:
                cur_stg.execute(f"SELECT COUNT(*) FROM dw.{tbl};")
                c_stg = cur_stg.fetchone()[0]
                cur_dw.execute(f"SELECT COUNT(*) FROM {tbl};")
                c_dw = cur_dw.fetchone()[0]
                if c_stg != c_dw:
                    dw_mismatches.append(f"{tbl} ({c_stg} vs {c_dw})")
            record(
                "Row count (Staging DW -> DW)",
                len(dw_mismatches) == 0,
                "All tables match" if not dw_mismatches else f"Mismatches: {', '.join(dw_mismatches)}",
            )

            # 3. Fact grain: fact_gym_revenue count == expected transaction lines from OLTP
            cur_oltp.execute(
                """
                SELECT
                    (SELECT COUNT(*) FROM member)
                  + (SELECT COUNT(*) FROM onedaypass)
                  + (SELECT COUNT(*) FROM soldvia)
                  + (SELECT COUNT(*) FROM special_events);
                """
            )
            expected_grain_count = cur_oltp.fetchone()[0]
            cur_dw.execute("SELECT COUNT(*) FROM fact_gym_revenue;")
            actual_fact_count = cur_dw.fetchone()[0]
            record(
                "Fact grain",
                expected_grain_count == actual_fact_count,
                f"Expected {expected_grain_count} rows, got {actual_fact_count} rows",
            )

            # 4. Totals: SUM(total_amount) in fact_gym_revenue == SUM from OLTP
            cur_oltp.execute(
                """
                SELECT
                    COALESCE((SELECT SUM(ms.mshpprice) FROM member m JOIN membership ms ON m.mshpid = ms.mshpid), 0)
                  + COALESCE((SELECT SUM(pc.price) FROM onedaypass p JOIN passcategory pc ON p.passcatid = pc.passcatid), 0)
                  + COALESCE((SELECT SUM(sv.quantity * mr.mrchprice) FROM soldvia sv JOIN merchandise mr ON sv.mrchid = mr.mrchid), 0)
                  + COALESCE((SELECT SUM(amount_charged) FROM special_events), 0);
                """
            )
            expected_total = float(cur_oltp.fetchone()[0])
            cur_dw.execute("SELECT COALESCE(SUM(total_amount), 0) FROM fact_gym_revenue;")
            actual_total = float(cur_dw.fetchone()[0])
            record(
                "Totals",
                abs(expected_total - actual_total) < 0.01,
                f"OLTP SUM = {expected_total:.2f}, DW SUM = {actual_total:.2f}",
            )

            # 5. Referential integrity: no fact row refers to a missing dimension row
            cur_dw.execute(
                """
                SELECT COUNT(*) FROM fact_gym_revenue f
                LEFT JOIN dim_date d ON f.date_key = d.date_key
                LEFT JOIN dim_member m ON f.member_key = m.member_key
                LEFT JOIN dim_item i ON f.item_key = i.item_key
                WHERE d.date_key IS NULL OR m.member_key IS NULL OR i.item_key IS NULL;
                """
            )
            orphan_count = cur_dw.fetchone()[0]
            record(
                "Referential integrity",
                orphan_count == 0,
                f"Orphan fact rows = {orphan_count}",
            )

            # 6. Duplicates: no duplicate business keys in dimensions
            cur_dw.execute(
                """
                SELECT
                    (SELECT COUNT(*) FROM (SELECT date_key FROM dim_date GROUP BY date_key HAVING COUNT(*) > 1) d)
                  + (SELECT COUNT(*) FROM (SELECT member_id FROM dim_member GROUP BY member_id HAVING COUNT(*) > 1) m)
                  + (SELECT COUNT(*) FROM (SELECT item_type, source_id FROM dim_item GROUP BY item_type, source_id HAVING COUNT(*) > 1) i);
                """
            )
            dup_count = cur_dw.fetchone()[0]
            record(
                "Duplicates",
                dup_count == 0,
                f"Duplicate business key groups = {dup_count}",
            )

            # 7. Nulls: no NULLs in required columns
            cur_dw.execute(
                """
                SELECT
                    (SELECT COUNT(*) FROM dim_date WHERE date_key IS NULL OR full_date IS NULL)
                  + (SELECT COUNT(*) FROM dim_member WHERE member_key IS NULL OR member_id IS NULL OR member_name IS NULL)
                  + (SELECT COUNT(*) FROM dim_item WHERE item_key IS NULL OR item_type IS NULL OR source_id IS NULL OR item_name IS NULL OR unit_price IS NULL)
                  + (SELECT COUNT(*) FROM fact_gym_revenue WHERE revenue_id IS NULL OR date_key IS NULL OR member_key IS NULL OR item_key IS NULL OR quantity IS NULL OR total_amount IS NULL);
                """
            )
            null_count = cur_dw.fetchone()[0]
            record(
                "Nulls",
                null_count == 0,
                f"Required-column NULL violations = {null_count}",
            )

        all_passed = all(passed for _, passed, _ in results)
        if not all_passed:
            raise AssertionError("One or more validation checks failed.")
        return True
    finally:
        conn_oltp.close()
        conn_stg.close()
        conn_dw.close()


if __name__ == "__main__":
    validate_data()
