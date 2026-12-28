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
MODULES = (
    "stock,product_expiry,mrp,purchase,sale_management,account,"
    "contacts,website_sale,l10n_ma,coop_adherente,coop_export_lot"
)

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

modules_ready = False
seed_ready = False
storefront_ready = False
business_ready = False
demo_seed_ready = False
try:
    db_conn = psycopg2.connect(host=HOST, user=USER, password=PASSWORD, dbname=DB_NAME)
    with db_conn.cursor() as cur:
        cur.execute(
            "SELECT name FROM ir_module_module WHERE state = 'installed' AND name = ANY(%s)",
            (MODULES.split(","),),
        )
        modules_ready = len(cur.fetchall()) == len(MODULES.split(","))
        if modules_ready:
            cur.execute("SELECT value FROM ir_config_parameter WHERE key = 'coop_tigmi.seed_complete'")
            row = cur.fetchone()
            seed_ready = bool(row and row[0] == "1")
            cur.execute("SELECT state FROM ir_module_module WHERE name = 'tigmi_website'")
            row = cur.fetchone()
            storefront_ready = bool(row and row[0] == "installed") 
            cur.execute("SELECT state FROM ir_module_module WHERE name = 'tigmi_business'")
            row = cur.fetchone()
            business_ready = bool(row and row[0] == "installed")
            cur.execute("SELECT value FROM ir_config_parameter WHERE key = 'coop_tigmi.demo_seed_complete'")
            row = cur.fetchone()
            demo_seed_ready = bool(row and row[0] == "1")
    db_conn.close()
except Exception:
    modules_ready = False
    seed_ready = False
    demo_seed_ready = False

def install_storefront():
    subprocess.run(
        ["odoo", "-c", "/etc/odoo/odoo.conf", "-d", DB_NAME,
         "-i", "tigmi_website", "--stop-after-init"],
        check=True,
    )

def install_business():
    subprocess.run(
        ["odoo", "-c", "/etc/odoo/odoo.conf", "-d", DB_NAME,
         "-i", "tigmi_business", "--stop-after-init"],
        check=True,
    )


def run_demo_seed():
    print(f"[odoo-init] Injection des données de démonstration métier (seed_demo.py) sur {DB_NAME}...")
    with open("/mnt/seed_demo.py", "r", encoding="utf-8") as f:
        demo_script = f.read()
    subprocess.run(
        [
            "odoo",
            "shell",
            "-c", "/etc/odoo/odoo.conf",
            "-d", DB_NAME,
            "--no-http",
        ],
        input=demo_script,
        text=True,
        check=True,
    )


if modules_ready and seed_ready:
    if not storefront_ready:
        install_storefront()
    if not business_ready:
        install_business()
    if not demo_seed_ready:
        run_demo_seed()
    print(f"[odoo-init] Base {DB_NAME} déjà initialisée, démarrage direct d'Odoo.")
    sys.exit(0)

def prepare_and_install_modules():
    print(f"[odoo-init] Préparation de la société marocaine sur {DB_NAME}...")
    subprocess.run(
        ["odoo", "-c", "/etc/odoo/odoo.conf", "-d", DB_NAME,
         "-i", "base", "--without-demo=all", "--stop-after-init"],
        check=True,
    )
    subprocess.run(
        ["odoo", "shell", "-c", "/etc/odoo/odoo.conf", "-d", DB_NAME, "--no-http"],
        input="""
country = env.ref('base.ma')
mad = env['res.currency'].with_context(active_test=False).search([('name', '=', 'MAD')], limit=1)
if mad:
    mad.active = True
env.company.write({'country_id': country.id, 'currency_id': mad.id})
env.cr.commit()
""",
        text=True,
        check=True,
    )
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

if not modules_ready:
    prepare_and_install_modules()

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

install_storefront()
install_business()
run_demo_seed()
print(f"[odoo-init] Base {DB_NAME} prête.")
