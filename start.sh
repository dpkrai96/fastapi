#!/bin/bash

# ══════════════════════════════════════════════════════════════
#  HRMS Lite — FastAPI Startup Script for Railway
# ══════════════════════════════════════════════════════════════

set -e  # Exit immediately on any error

echo "======================================"
echo "  HRMS Lite API — Starting up..."
echo "======================================"

# ── Step 1: Verify Python ─────────────────────────────────────
echo "[1/5] Checking Python version..."
python --version

# ── Step 2: Install dependencies ──────────────────────────────
echo "[2/5] Installing dependencies..."
pip install --no-cache-dir -r requirements.txt

# ── Step 3: Verify MySQL connection ───────────────────────────
echo "[3/5] Waiting for MySQL to be ready..."

MAX_RETRIES=30
RETRY_DELAY=2
count=0

while [ $count -lt $MAX_RETRIES ]; do
  python -c "
import pymysql, os, sys
try:
    conn = pymysql.connect(
        host=os.getenv('MYSQL_HOST', 'mysql-production-49ca.up.railway.app'),
        port=int(os.getenv('MYSQL_PORT', 3306)),
        user=os.getenv('MYSQL_USER', 'root'),
        password=os.getenv('MYSQL_PASSWORD', 'chPSbnKcLGzmKRAgphJtIgNzViAmDqQr'),
        database=os.getenv('MYSQL_DATABASE', 'hrms_lite'),
        connect_timeout=5
    )
    conn.close()
    print('  MySQL connection successful.')
    sys.exit(0)
except Exception as e:
    print(f'  MySQL not ready yet: {e}')
    sys.exit(1)
" && break

  count=$((count + 1))
  echo "  Retry $count/$MAX_RETRIES — waiting ${RETRY_DELAY}s..."
  sleep $RETRY_DELAY
done

if [ $count -eq $MAX_RETRIES ]; then
  echo "ERROR: Could not connect to MySQL after $MAX_RETRIES retries. Exiting."
  exit 1
fi

# ── Step 4: Run DB migrations / table creation ────────────────
echo "[4/5] Initializing database tables..."
python -c "
from main import Base, engine
Base.metadata.create_all(bind=engine)
print('  Database tables are ready.')
"

# ── Step 5: Start the server ──────────────────────────────────
echo "[5/5] Starting Uvicorn server..."
echo "  HOST: 0.0.0.0"
echo "  PORT: ${PORT:-8000}"
echo "======================================"

exec uvicorn main:app \
  --host 0.0.0.0 \
  --port "${PORT:-8000}" \
  --workers "${WEB_CONCURRENCY:-2}" \
  --log-level "${LOG_LEVEL:-info}" \
  --proxy-headers \
  --forwarded-allow-ips "*"