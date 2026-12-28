# Coopérative TIGMI ARGANE — Projet ERP Odoo (Groupe 1 · 5DDSIT)

Environnement Docker et modules Odoo sur mesure pour la gestion de la **Coopérative TIGMI ARGANE** (Essaouira) : collecte des noix d'argan auprès des adhérentes, barèmes par qualité, pressage/mise en flacons, traçabilité bio et export.

---

## 1. Structure du dépôt

```text
odoo_docker/
├── docker-compose.yml             # PostgreSQL 16 + initialisation auto (odoo-init) + Odoo 19
├── docker-init.py                 # Script d'auto-initialisation de la base g1_tigmi
├── init_tigmi_clean.py            # Socle Maroc/MAD, données Argan, paramétrage et 5 acteurs
├── comptes_acteurs_g1_tigmi.txt   # Récapitulatif rapide des logins et mots de passe
├── config/
│   └── odoo.conf                  # Configuration Odoo (addons_path, master password, DB)
└── extra-addons/
    ├── coop_adherente/            # Module 1 : Adhérentes, barèmes, livraisons, paiement, PDF
    └── coop_export_lot/           # Module 2 : Extension stock.lot, analyses labo, traçabilité PDF
```

---

## 2. Démarrage rapide (pour votre collègue)

### Prérequis
- **Docker** et **Docker Compose** (Docker Desktop sous Windows/macOS).
- Port **8069** disponible.

### Lancer le projet
À la racine du projet (`odoo_docker/`), exécutez simplement :

```powershell
docker compose up -d
```

Au **premier démarrage**, le conteneur `odoo-init` crée automatiquement la base **`g1_tigmi`** (sans les données de démo américaines), installe les modules en français, configure la société **Coopérative TIGMI ARGANE** en **MAD** et injecte les données métier + les 5 utilisateurs.

Suivez l'avancement de l'initialisation (environ 1 à 2 minutes la première fois) :

```powershell
docker compose logs -f odoo-init
```

Une fois terminé, ouvrez Odoo dans votre navigateur : **http://localhost:8069**

> **Si vous aviez déjà une ancienne base `g1_tigmi` (avec `$ USD` ou données de démo standard) :**
> réinitialisez les volumes avant de relancer *(attention : supprime les bases locales existantes, faites une sauvegarde avant si besoin)* :
> ```powershell
> docker compose down -v
> docker compose up -d
> ```

---

## 3. Comptes des acteurs (`g1_tigmi`)

Mot de passe commun des 5 acteurs : **`tigmi2026`** *(aussi disponible dans `comptes_acteurs_g1_tigmi.txt`)*.

| Acteur | Login / Email | Mot de passe | Accès Odoo |
| :--- | :--- | :--- | :--- |
| **Présidente** | `presidente@tigmi-argane.ma` | `tigmi2026` | Administratrice (valide paiements et qualité) |
| **Responsable collecte** | `collecte@tigmi-argane.ma` | `tigmi2026` | Collecte : utilisateur |
| **Responsable production** | `production@tigmi-argane.ma` | `tigmi2026` | Fabrication, Inventaire |
| **Commerciale export** | `export@tigmi-argane.ma` | `tigmi2026` | Ventes, Facturation |
| **Adhérente** | `adherente@tigmi-argane.ma` | `tigmi2026` | Portail (fiche `[ADH-0001] Fatima AIT BRAHIM`) |

- **Compte technique par défaut** : `admin` / `admin`
- **Master Password (Database Manager)** : `your_master_password` (dans `config/odoo.conf`)

---

## 4. Périmètre installé automatiquement

### Modules développés
1. **`coop_adherente`** :
   - Modèles `coop.adherente` (`[N°] Nom`, CIN unique, cotisation, compte portail), `coop.bareme` (1 barème actif par qualité A/B/C), `coop.livraison` (`Brouillon → Validée → Payée`).
   - Règles métier : calcul automatique du montant selon le barème à la date de livraison, blocage si cotisation impayée, verrouillage après validation, paiement groupé mensuel.
   - Vue graphique (kilos livrés par mois) et rapport PDF QWeb (relevé mensuel d'adhérente).
2. **`coop_export_lot`** :
   - Extension de `stock.lot` (onglet **Export** : certificat bio, pays destination, livraisons d'origine proposées depuis l'OF, traçabilité vers les adhérentes) et modèle `coop.analyse` (`conforme` si acidité `≤ 0,8 %`).
   - Blocage des livraisons export (`stock.picking`) si lot non conforme ou si certificat bio manquant pour l'Union européenne.
   - Rapport PDF QWeb (fiche de traçabilité lot → adhérentes).

### Applications standard pré-paramétrées
- **Inventaire** (`stock` + `product_expiry`) : lots, dates d'expiration, emplacements **Collecte** et **Boutique**.
- **Fabrication** (`mrp`) : produits argan/amlou et nomenclatures (*Noix → Huile vrac → Flacon 100 ml / 250 ml / Amlou 200 g*).
- **Achats** (`purchase`) : 3 fournisseurs marocains et règles min/max sur les flacons vides.
- **Ventes** (`sale_management`) : listes de prix **Tarif Boutique (MAD)** et **Tarif Export (EUR)**, condition de paiement **Export 30 jours net**, clients importateurs et boutique.

Les modules `website_sale`, `contacts` et `l10n_ma` sont également installés automatiquement.
La boutique TIGMI ARGANE est disponible sur la page d’accueil du site. Le module
`tigmi_website` publie six articles de démonstration et active le prestataire de paiement
Demo en mode test. Les prix ajoutés pour les articles de démonstration sont à vérifier
avant toute mise en production.

---

## 5. Commandes utiles au quotidien

```powershell
# Démarrer / arrêter sans perdre les données
docker compose up -d
docker compose stop

# Voir les logs Odoo en direct
docker compose logs -f odoo

# Mettre à jour les modules custom après une modification Python/XML
docker compose exec odoo odoo -c /etc/odoo/odoo.conf -d g1_tigmi -u coop_adherente,coop_export_lot --stop-after-init
docker compose restart odoo

# Sauvegarder la base g1_tigmi
docker compose exec -T db pg_dump -U odoo g1_tigmi > backup_g1_tigmi.sql
```

### Conventions Git d'équipe
- Un commit par fonctionnalité avec un message clair (ex. `feat(coop_adherente): ajout relevé PDF mensuel`).
- Ne pas commiter les sauvegardes `.sql` volumineuses ni les fichiers temporaires IDE.

## 6. Gestion complémentaire et portail

Le module `tigmi_business` est installé automatiquement après l'initialisation.
Il charge le plan marocain si la société n'a pas encore de comptes, vérifie la
présence de TVA à 20 % (vente et achat), crée les étiquettes Adhérente et
Importateur et associe les contacts aux adhérentes existantes. Les clients
étrangers sont étiquetés Importateur lors de cette installation.

Le portail propose **Mes livraisons TIGMI** à l'adresse `/my/tigmi-livraisons`.
Il affiche les livraisons validées ou payées de l'adhérente liée au compte.
Le projet **TIGMI ARGANE — Projet ERP** contient six tâches hebdomadaires,
avec des échéances calculées depuis la date d'installation.

Pour vérifier les données et générer les deux rapports PDF depuis le shell Odoo,
exécuter le script `scripts/verify_tigmi_business.py` dans un shell Odoo sur
`g1_tigmi`. Il affiche les nombres de comptes, taxes, étiquettes et tâches,
puis contrôle la génération des PDF. Il ne modifie pas les données métier.

Sur une base existante, démarrer avec `docker compose up -d` pour installer
le module s'il manque. Pour appliquer des modifications ultérieures au module,
utiliser la commande de mise à jour Odoo avec `-u tigmi_business`. Le hook
d'installation s'exécute uniquement à la première installation. Vérifier le
régime fiscal applicable avant toute utilisation réelle.
