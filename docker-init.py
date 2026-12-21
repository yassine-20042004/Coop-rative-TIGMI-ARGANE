# -*- coding: utf-8 -*-
"""
Script d'initialisation automatique exécuté par le service docker `odoo-init`.
Crée et initialise la base `g1_tigmi` (sans données de démo standard, en français,
avec les modules standard + coop_adherente + coop_export_lot et le paramétrage
Coopérative TIGMI ARGANE) uniquement si la base n'est pas encore prête.
"""

import os
import subprocess
import sys
import time
import psycopg2

HOST = os.environ.get("HOST", "db")
USER = os.environ.get("USER", "odoo")
PASSWORD = os.environ.get("PASSWORD", "odoo")
DB_NAME = os.environ.get("ODOO_DB", "g1_tigmi")
MODULES = "stock,product_expiry,mrp,purchase,sale_management,coop_adherente,coop_export_lot"

conn = None
for _ in range(30):
    try:
        conn = psycopg2.connect(host=HOST, user=USER, password=PASSWORD, dbname="postgres")
        conn.autocommit = True
        break
    except Exception:
        time.sleep(2)

if conn is None:
    sys.exit("[odoo-init] Impossible de joindre PostgreSQL.")

with conn.cursor() as cur:
    cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (DB_NAME,))
    if cur.fetchone() is None:
        print(f"[odoo-init] Création de la base {DB_NAME}...")
        cur.execute(f'CREATE DATABASE "{DB_NAME}"')
conn.close()

already_ready = False
try:
    db_conn = psycopg2.connect(host=HOST, user=USER, password=PASSWORD, dbname=DB_NAME)
    with db_conn.cursor() as cur:
        cur.execute("SELECT state FROM ir_module_module WHERE name = 'coop_export_lot'")
        row = cur.fetchone()
        if row and row[0] == "installed":
            already_ready = True
    db_conn.close()
except Exception:
    already_ready = False

if already_ready:
    print(f"[odoo-init] Base {DB_NAME} déjà initialisée, démarrage direct d'Odoo.")
    sys.exit(0)

print(f"[odoo-init] Installation des modules sur {DB_NAME} (sans démo US, langue fr_FR)...")
subprocess.run(
    [
        "odoo",
        "-c", "/etc/odoo/odoo.conf",
        "-d", DB_NAME,
        "-i", MODULES,
        "--without-demo=all",
        "--load-language=fr_FR",
        "--stop-after-init",
    ],
    check=True,
)

print(f"[odoo-init] Injection du socle Coopérative TIGMI ARGANE (MAD, produits, acteurs)...")
with open("/mnt/init_tigmi_clean.py", "r", encoding="utf-8") as f:
    init_script = f.read()

subprocess.run(
    [
        "odoo",
        "shell",
        "-c", "/etc/odoo/odoo.conf",
        "-d", DB_NAME,
        "--no-http",
    ],
    input=init_script,
    text=True,
    check=True,
)

print(f"[odoo-init] Base {DB_NAME} prête.")
