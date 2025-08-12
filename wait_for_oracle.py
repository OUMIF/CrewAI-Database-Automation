# wait_for_oracle.py
import time
import oracledb
import sys

print("🔄 Attente d'Oracle XE...")
max_attempts = 20
attempt = 0

while attempt < max_attempts:
    try:
        conn = oracledb.connect(user="system", password="Oracle123", dsn="oracle-db:1521/XE")
        conn.close()
        print("✅ Oracle XE est prêt !")
        break
    except Exception:
        attempt += 1
        print(f"⏳ Tentative {attempt}/{max_attempts} - Oracle pas prêt, attente 15s...")
        time.sleep(15)

if attempt >= max_attempts:
    print("❌ Impossible de se connecter à Oracle")
    sys.exit(1)

# Lancer le script principal
exec(open('src/main.py').read())
