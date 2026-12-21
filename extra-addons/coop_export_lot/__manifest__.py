{
    'name': "Coopérative Argane — Traçabilité des Lots Export",
    'summary': "Traçabilité des lots d'huile d'argan de la collecte à l'exportation et analyses qualité",
    'description': """
Module métier pour la Coopérative TIGMI ARGANE (Essaouira).
Fonctionnalités :
- Extension de stock.lot avec certificat bio, pays de destination et livraisons d'origine
- Proposition des livraisons d'origine à partir des ordres de fabrication (mrp)
- Gestion des analyses laboratoire (acidité <= 0,8 % pour conformité)
- Blocage des livraisons export non conformes ou sans certificat bio pour l'UE
- Fiche de traçabilité PDF (QWeb) remontant du lot jusqu'aux adhérentes
    """,
    'author': "Groupe 1 — 5DDSIT EMSI Tanger",
    'category': 'Inventory/Traceability',
    'version': '18.0.1.0.0',
    'license': 'LGPL-3',
    'depends': ['stock', 'mrp', 'coop_adherente', 'mail'],
    'data': [
        'security/coop_export_lot_security.xml',
        'security/ir.model.access.csv',
        'data/ir_sequence_data.xml',
        'report/lot_tracabilite_report.xml',
        'views/coop_analyse_views.xml',
        'views/stock_lot_views.xml',
        'views/menu.xml',
    ],
    'demo': [
        'demo/coop_export_lot_demo.xml',
    ],
    'installable': True,
    'application': False,
}
