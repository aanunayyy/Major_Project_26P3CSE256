import sys
from pathlib import Path

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(backend_dir))

from app.database.init_db import init_db

if __name__ == "__main__":
    print("Executing database initialization...")
    init_db()
    print("Database tables initialized successfully.")
