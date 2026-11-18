import logging
from sqlalchemy import text, inspect
from app.database.session import Base, engine
from app.models import Crop, Market, PriceRecord, PriceForecast, ModelMetric  # noqa: F401

logger = logging.getLogger(__name__)


def migrate_schema():
    """
    Safe schema-update migration: checks existing tables and adds missing columns/tables
    without dropping or recreating existing tables.
    """
    inspector = inspect(engine)
    existing_tables = inspector.get_table_names()

    # 1. Ensure all registered declarative tables exist
    Base.metadata.create_all(bind=engine)

    # 2. Check and migrate price_records table columns
    if "price_records" in existing_tables:
        columns = [c["name"] for c in inspector.get_columns("price_records")]
        if "arrival_qty_tonnes" not in columns:
            logger.info("Migrating schema: Adding arrival_qty_tonnes column to price_records...")
            with engine.connect() as conn:
                conn.execute(text("ALTER TABLE price_records ADD COLUMN arrival_qty_tonnes FLOAT;"))
                conn.commit()
            logger.info("Column arrival_qty_tonnes added successfully.")


def init_db() -> None:
    """Initializes and updates database schema safely."""
    logger.info("Initializing and verifying database schema...")
    migrate_schema()
    logger.info("Database schema verification completed.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    init_db()
