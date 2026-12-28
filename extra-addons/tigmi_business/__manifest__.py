{
    'name': 'TIGMI ARGANE — Gestion et portail',
    'version': '19.0.1.0.0',
    'license': 'LGPL-3',
    'author': 'Groupe 1 — TIGMI ARGANE',
    'depends': ['coop_adherente', 'portal', 'project', 'account', 'l10n_ma'],
    'data': ['views/portal_templates.xml'],
    'post_init_hook': 'post_init_hook',
    'installable': True,
}
