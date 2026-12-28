from datetime import timedelta

from odoo import fields


def post_init_hook(env):
    company = env.company
    Account = env['account.account'].with_company(company)
    # Odoo loads the Moroccan chart through its localization template.
    if not Account.search_count([('company_ids', 'in', company.ids)]):
        env['account.chart.template'].try_loading('ma', company, install_demo=False)

    Tax = env['account.tax'].with_company(company)
    for usage, label in [('sale', 'TVA vente 20%'), ('purchase', 'TVA achat 20%')]:
        if not Tax.search_count([
            ('company_id', '=', company.id), ('type_tax_use', '=', usage),
            ('amount_type', '=', 'percent'), ('amount', '=', 20), ('active', '=', True),
        ]):
            Tax.create({
                'name': label, 'company_id': company.id, 'type_tax_use': usage,
                'amount_type': 'percent', 'amount': 20,
            })

    Category = env['res.partner.category']
    member_tag = Category.search([('name', '=', 'Adhérente')], limit=1) or Category.create({'name': 'Adhérente'})
    importer_tag = Category.search([('name', '=', 'Importateur')], limit=1) or Category.create({'name': 'Importateur'})
    Partner = env['res.partner']
    for member in env['coop.adherente'].with_context(active_test=False).search([]):
        partner = member.partner_id or member.user_id.partner_id
        if not partner:
            partner = Partner.search([('name', '=', member.name)], limit=1)
        if not partner:
            partner = Partner.create({'name': member.name, 'phone': member.phone})
        partner.write({'category_id': [(4, member_tag.id)]})
        member.partner_id = partner
    importers = Partner.search([
        ('customer_rank', '>', 0), ('country_id', '!=', False),
        ('country_id', '!=', env.ref('base.ma').id),
    ])
    importers.write({'category_id': [(4, importer_tag.id)]})

    project = env['project.project'].search([('name', '=', 'TIGMI ARGANE — Projet ERP')], limit=1)
    if not project:
        project = env['project.project'].create({'name': 'TIGMI ARGANE — Projet ERP'})
    today = fields.Date.today()
    weeks = [
        ('S1 — Cadrage', 'Contexte, acteurs, AS-IS et périmètre. Préparer la note de cadrage.'),
        ('S2 — Conception', 'Décrire le TO-BE, arbitrer les écarts et concevoir les modèles.'),
        ('S3 — Paramétrage', 'Configurer les applications, importer les données et sauvegarder la base.'),
        ('S4 — Collecte', 'Développer coop_adherente et vérifier les livraisons et relevés.'),
        ('S5 — Traçabilité', 'Développer coop_export_lot et tester le parcours intégré.'),
        ('S6 — Recette et soutenance', 'Rejouer le scénario, rédiger le rapport et préparer les diapositives.'),
    ]
    for index, (name, description) in enumerate(weeks):
        if not env['project.task'].search_count([('project_id', '=', project.id), ('name', '=', name)]):
            env['project.task'].create({
                'name': name, 'project_id': project.id, 'description': description,
                'date_deadline': today + timedelta(days=7 * (index + 1)),
            })
