import os
import logging
from datetime import date, timedelta
from psycopg2.extras import execute_batch
from etl.db import get_connection

log_dir = os.path.join(os.path.dirname(__file__), "..", "logs")
os.makedirs(log_dir, exist_ok=True)

logger = logging.getLogger("etl.transform")
if not logger.handlers:
    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
    fh = logging.FileHandler(os.path.join(log_dir, "transform.log"))
    fh.setFormatter(fmt)
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(fh)
    logger.addHandler(sh)

UNKNOWN_DATE_KEY = 19000101
UNKNOWN_DATE = date(1900, 1, 1)


def prepare_staging_dw(cur):
    """6a. Truncate all tables in the staging dw schema in safe order."""
    cur.execute(
        "TRUNCATE TABLE dw.fact_gym_revenue, dw.dim_date, dw.dim_member, dw.dim_item CASCADE;"
    )
    logger.info("Staging dw tables truncated.")


def transform_dim_date(cur) -> int:
    """6b. Generate date dimension covering full data range plus safety margin."""
    cur.execute(
        """
        SELECT MIN(d), MAX(d) FROM (
            SELECT msdate_payed AS d FROM oltp.member
            UNION ALL
            SELECT passdate AS d FROM oltp.onedaypass
            UNION ALL
            SELECT trans_date AS d FROM oltp.saletransact
            UNION ALL
            SELECT event_date AS d FROM oltp.special_events
        ) all_dates;
        """
    )
    min_d, max_d = cur.fetchone()
    if min_d is None or max_d is None:
        min_d = date(2004, 1, 1)
        max_d = date(2004, 1, 31)

    start_date = min_d - timedelta(days=30)
    end_date = max_d + timedelta(days=30)

    rows = []
    # Unknown / fallback date row
    rows.append((
        UNKNOWN_DATE_KEY,
        UNKNOWN_DATE,
        UNKNOWN_DATE.day,
        UNKNOWN_DATE.month,
        UNKNOWN_DATE.strftime("%B"),
        (UNKNOWN_DATE.month - 1) // 3 + 1,
        UNKNOWN_DATE.year,
        UNKNOWN_DATE.strftime("%A"),
        UNKNOWN_DATE.weekday() >= 5,
    ))

    current = start_date
    while current <= end_date:
        date_key = int(current.strftime("%Y%m%d"))
        quarter = (current.month - 1) // 3 + 1
        is_weekend = current.weekday() >= 5
        rows.append((
            date_key,
            current,
            current.day,
            current.month,
            current.strftime("%B"),
            quarter,
            current.year,
            current.strftime("%A"),
            is_weekend,
        ))
        current += timedelta(days=1)

    execute_batch(
        cur,
        """
        INSERT INTO dw.dim_date (
            date_key, full_date, day, month, month_name,
            quarter, year, day_of_week, is_weekend
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
        """,
        rows,
    )
    logger.info(f"dw.dim_date loaded: {len(rows)} rows")
    return len(rows)


def _parse_corp_name_and_zip(corp_name_location: str) -> tuple[str, str]:
    """Parse 'Sears, Chicago 60640' into ('Sears', '60640')."""
    if not corp_name_location:
        return ("Unknown", "Unknown")
    parts = [p.strip() for p in corp_name_location.split(",")]
    name = parts[0] if parts and parts[0] else "Unknown"
    zip_code = "Unknown"
    if len(parts) > 1:
        tokens = parts[1].split()
        if tokens and tokens[-1].isdigit():
            zip_code = tokens[-1]
    return (name, zip_code)


def transform_dim_member(cur) -> int:
    """6c. Build dim_member from oltp.member and oltp.special_events."""
    cur.execute("SELECT membid, membname, membzip FROM oltp.member;")
    oltp_members = cur.fetchall()

    cur.execute("SELECT corp_cust_id, corp_name_location FROM oltp.special_events;")
    corp_customers = cur.fetchall()

    deduped = {}
    for membid, membname, membzip in oltp_members:
        biz_key = (membid or "").strip()
        if not biz_key or biz_key in deduped:
            continue
        clean_name = (membname or "Unknown").strip()
        clean_zip = (membzip or "Unknown").strip() or "Unknown"
        deduped[biz_key] = (clean_name, clean_zip)

    for corp_id, corp_loc in corp_customers:
        biz_key = (corp_id or "").strip()
        if not biz_key or biz_key in deduped:
            continue
        clean_name, clean_zip = _parse_corp_name_and_zip(corp_loc)
        deduped[biz_key] = (clean_name, clean_zip)

    rows = [(-1, "UNKNOWN", "Unknown Member", "Unknown")]
    for idx, (biz_key, (name, zip_code)) in enumerate(sorted(deduped.items()), start=1):
        rows.append((idx, biz_key, name, zip_code))

    execute_batch(
        cur,
        """
        INSERT INTO dw.dim_member (member_key, member_id, member_name, zip_code)
        VALUES (%s, %s, %s, %s);
        """,
        rows,
    )
    logger.info(f"dw.dim_member loaded: {len(rows)} rows")
    return len(rows)


def transform_dim_item(cur) -> int:
    """6c. Build dim_item from membership, passcategory, merchandise, and special_events."""
    deduped = {}

    cur.execute("SELECT mshpid, mshpname, mshpprice FROM oltp.membership;")
    for mshpid, mshpname, mshpprice in cur.fetchall():
        key = ("Membership", (mshpid or "").strip())
        if key[1] and key not in deduped:
            deduped[key] = ((mshpname or "Unknown").strip(), mshpprice or 0)

    cur.execute("SELECT passcatid, catname, price FROM oltp.passcategory;")
    for passcatid, catname, price in cur.fetchall():
        key = ("Day Pass", (passcatid or "").strip())
        if key[1] and key not in deduped:
            deduped[key] = ((catname or "Unknown").strip(), price or 0)

    cur.execute("SELECT mrchid, mrchname, mrchprice FROM oltp.merchandise;")
    for mrchid, mrchname, mrchprice in cur.fetchall():
        key = ("Merchandise", (mrchid or "").strip())
        if key[1] and key not in deduped:
            deduped[key] = ((mrchname or "Unknown").strip(), mrchprice or 0)

    cur.execute(
        "SELECT event_type_code, event_type, amount_charged FROM oltp.special_events;"
    )
    for code, event_type, amount_charged in cur.fetchall():
        key = ("Special Event", (code or "").strip())
        if key[1] and key not in deduped:
            # Clean trailing comma and extra spaces (e.g. 'All Day Rental,' -> 'All Day Rental')
            clean_name = (event_type or "Unknown").strip().rstrip(",").strip()
            deduped[key] = (clean_name, amount_charged or 0)

    rows = [(-1, "Unknown", "UNKNOWN", "Unknown Item", 0)]
    for idx, ((item_type, source_id), (item_name, unit_price)) in enumerate(
        sorted(deduped.items()), start=1
    ):
        rows.append((idx, item_type, source_id, item_name, unit_price))

    execute_batch(
        cur,
        """
        INSERT INTO dw.dim_item (item_key, item_type, source_id, item_name, unit_price)
        VALUES (%s, %s, %s, %s, %s);
        """,
        rows,
    )
    logger.info(f"dw.dim_item loaded: {len(rows)} rows")
    return len(rows)


def transform_fact_gym_revenue(cur) -> int:
    """6d. Build fact_gym_revenue at transaction line-item grain with surrogate key lookups."""
    cur.execute("SELECT member_id, member_key FROM dw.dim_member;")
    member_map = {row[0]: row[1] for row in cur.fetchall()}

    cur.execute("SELECT item_type, source_id, item_key FROM dw.dim_item;")
    item_map = {(row[0], row[1]): row[2] for row in cur.fetchall()}

    cur.execute("SELECT full_date, date_key FROM dw.dim_date;")
    date_map = {row[0]: row[1] for row in cur.fetchall()}

    # Extract all revenue-generating events at their natural grain
    cur.execute(
        """
        SELECT m.msdate_payed AS trans_date, m.membid AS member_id,
               'Membership' AS item_type, m.mshpid AS source_id,
               1 AS quantity, ms.mshpprice AS total_amount
        FROM oltp.member m
        JOIN oltp.membership ms ON m.mshpid = ms.mshpid

        UNION ALL

        SELECT p.passdate AS trans_date, p.membid AS member_id,
               'Day Pass' AS item_type, p.passcatid AS source_id,
               1 AS quantity, pc.price AS total_amount
        FROM oltp.onedaypass p
        JOIN oltp.passcategory pc ON p.passcatid = pc.passcatid

        UNION ALL

        SELECT st.trans_date AS trans_date, st.membid AS member_id,
               'Merchandise' AS item_type, sv.mrchid AS source_id,
               sv.quantity AS quantity, (sv.quantity * mr.mrchprice) AS total_amount
        FROM oltp.soldvia sv
        JOIN oltp.saletransact st ON sv.strid = st.strid
        JOIN oltp.merchandise mr ON sv.mrchid = mr.mrchid

        UNION ALL

        SELECT se.event_date AS trans_date, se.corp_cust_id AS member_id,
               'Special Event' AS item_type, se.event_type_code AS source_id,
               1 AS quantity, se.amount_charged AS total_amount
        FROM oltp.special_events se;
        """
    )
    raw_facts = cur.fetchall()

    missing_member_count = 0
    missing_item_count = 0
    missing_date_count = 0

    fact_rows = []
    for idx, (trans_date, member_id, item_type, source_id, qty, total_amt) in enumerate(
        raw_facts, start=1
    ):
        date_key = date_map.get(trans_date)
        if date_key is None:
            date_key = UNKNOWN_DATE_KEY
            missing_date_count += 1

        clean_member_id = (member_id or "").strip()
        member_key = member_map.get(clean_member_id)
        if member_key is None:
            member_key = -1
            missing_member_count += 1

        clean_source_id = (source_id or "").strip()
        item_key = item_map.get((item_type, clean_source_id))
        if item_key is None:
            item_key = -1
            missing_item_count += 1

        fact_rows.append((idx, date_key, member_key, item_key, qty, total_amt))

    if missing_member_count or missing_item_count or missing_date_count:
        logger.warning(
            f"Unknown key fallbacks used - member: {missing_member_count}, "
            f"item: {missing_item_count}, date: {missing_date_count}"
        )

    execute_batch(
        cur,
        """
        INSERT INTO dw.fact_gym_revenue (
            revenue_id, date_key, member_key, item_key, quantity, total_amount
        ) VALUES (%s, %s, %s, %s, %s, %s);
        """,
        fact_rows,
    )
    logger.info(f"dw.fact_gym_revenue loaded: {len(fact_rows)} rows")
    return len(fact_rows)


def transform_data() -> dict[str, int]:
    """Run full transformation inside staging_db (oltp schema -> dw schema)."""
    conn = get_connection(os.getenv("DB_NAME_STAGING", "staging_db"))
    counts = {}
    try:
        with conn.cursor() as cur:
            logger.info("=== Memulai Transformasi: staging_db.oltp -> staging_db.dw ===")
            prepare_staging_dw(cur)
            counts["dim_date"] = transform_dim_date(cur)
            counts["dim_member"] = transform_dim_member(cur)
            counts["dim_item"] = transform_dim_item(cur)
            counts["fact_gym_revenue"] = transform_fact_gym_revenue(cur)
        conn.commit()
        logger.info("=== Transformasi Step 6 Berhasil Selesai ===")
        return counts
    except Exception as e:
        conn.rollback()
        logger.error(f"Transformasi gagal: {e}")
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    transform_data()
