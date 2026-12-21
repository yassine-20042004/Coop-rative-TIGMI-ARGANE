{
    'name': "Coopérative Argane — Adhérentes et Collecte",
    'summary': "Gestion des adhérentes, barèmes et livraisons de noix d'argan",
    'description': """
Module métier pour la Coopérative TIGMI ARGANE (Essaouira).
Fonctionnalités :
- Fiches des adhérentes avec suivi de cotisation et compte portail
- Barème de prix par qualité (A, B, C) et date d'application
- Enregistrement et validation des livraisons de noix d'argan
- Calcul automatique des montants et paiement groupé mensuel
- Vue graphique des kilos livrés par mois et relevé mensuel PDF (QWeb)
    """,
    'author': "Groupe 1 — 5DDSIT EMSI Tanger",
    'category': 'Agriculture/Cooperative',
    'version': '18.0.1.0.0',
    'license': 'LGPL-3',
    'depends': ['base', 'mail', 'stock'],
    'data': [
        'security/coop_adherente_security.xml',
        'security/ir.model.access.csv',
        'data/ir_sequence_data.xml',
        'data/bareme_data.xml',
        'report/releve_adherente_report.xml',
        'views/coop_adherente_views.xml',
        'views/coop_bareme_views.xml',
        'views/coop_livraison_views.xml',
        'views/menu.xml',
    ],
    'demo': [
        'demo/coop_adherente_demo.xml',
    ],
    'installable': True,
    'application': True,
}
