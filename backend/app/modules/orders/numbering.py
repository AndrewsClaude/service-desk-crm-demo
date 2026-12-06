from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

NUMBER_SEQUENCE = "repair_order_number_seq"


def generate_order_number(db: Session) -> str:
    sequence = db.execute(text(f"SELECT nextval('{NUMBER_SEQUENCE}')")).scalar_one()
    return f"SD-{datetime.now(UTC).year}-{sequence:06d}"
