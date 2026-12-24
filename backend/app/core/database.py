from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings

# How many API requests use the database at once. More of them would not be faster.
REQUEST_CONNECTIONS = 15
# Kept free for live connections, which open short sessions of their own.
LIVE_CONNECTIONS = 5

engine = create_engine(
    get_settings().database_url,
    pool_pre_ping=True,
    pool_size=REQUEST_CONNECTIONS,
    max_overflow=LIVE_CONNECTIONS,
)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
