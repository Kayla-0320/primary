"""数据库连通性快速测试脚本。"""
import time

from app.core.config import settings
from sqlalchemy import create_engine, text

print(f"DB URL: {settings.DATABASE_URL[:60]}...")
print(f"Skip PWD: {settings.auth_skip_password_check_enabled}")

t0 = time.time()
engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True)
with engine.connect() as conn:
    r = conn.execute(text("SELECT count(*) FROM users")).scalar()
    print(f"Users count: {r} (took {time.time()-t0:.2f}s)")

    r2 = conn.execute(
        text("SELECT email, role_code, status FROM users WHERE email = :email"),
        {"email": "admin@example.edu.cn"},
    ).fetchone()
    print(f"Admin user: {r2} (took {time.time()-t0:.2f}s)")
print("DB test OK!")
