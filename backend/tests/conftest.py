import os

os.environ.setdefault("DATABASE_URL", "mysql+aiomysql://u:p@localhost:3306/db")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("FAMILY_PIN", "1234")
os.environ.setdefault("JWT_SECRET", "test-secret-for-pytest-only-0123456789abcdef")