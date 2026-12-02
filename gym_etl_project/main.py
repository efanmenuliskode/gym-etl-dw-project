import os
import sys
import time
import logging
from datetime import datetime

from etl.extract import extract_data
from etl.transform import transform_data
from etl.load import load_data
from etl.validate import validate_data

log_dir = os.path.join(os.path.dirname(__file__), "logs")
os.makedirs(log_dir, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(os.path.join(log_dir, "pipeline.log")),
        logging.StreamHandler(),
    ],
)


def run_pipeline():
    start_ts = datetime.now()
    t0 = time.perf_counter()
    logging.info("==========================================")
    logging.info("Starting Fit-World Gym ETL Pipeline")
    logging.info(f"Start time: {start_ts.isoformat(timespec='seconds')}")
    logging.info("==========================================")

    transform_counts = {}
    load_counts = {}
    status = "FAILURE"

    try:
        logging.info("[1/4] Running Extract...")
        extract_data()

        logging.info("[2/4] Running Transform...")
        transform_counts = transform_data()

        logging.info("[3/4] Running Load...")
        load_counts = load_data()

        logging.info("[4/4] Running Validate...")
        validate_data()

        status = "SUCCESS"
    except Exception as e:
        logging.error(f"Pipeline stopped due to error: {e}")
        raise
    finally:
        end_ts = datetime.now()
        elapsed = round(time.perf_counter() - t0, 3)
        logging.info("==========================================")
        logging.info("ETL Pipeline Summary")
        logging.info(f"Status     : {status}")
        logging.info(f"Start Time : {start_ts.isoformat(timespec='seconds')}")
        logging.info(f"End Time   : {end_ts.isoformat(timespec='seconds')}")
        logging.info(f"Duration   : {elapsed}s")
        if transform_counts:
            logging.info(f"Transform (staging.dw): {transform_counts}")
        if load_counts:
            logging.info(f"Load (dw_db)          : {load_counts}")
        logging.info("==========================================")


if __name__ == "__main__":
    try:
        run_pipeline()
    except Exception:
        sys.exit(1)
