"""Run through Odoo shell on the initialized database."""
company = env.company
accounts = env['account.account'].search_count([('company_ids', 'in', company.ids)])
print('Moroccan chart accounts:', accounts, 'country:', company.country_id.code)
for usage in ('sale', 'purchase'):
    taxes = env['account.tax'].search_count([
        ('company_id', '=', company.id), ('type_tax_use', '=', usage),
        ('amount_type', '=', 'percent'), ('amount', '=', 20),
    ])
    print('20% tax', usage, taxes)
for name in ('Adhérente', 'Importateur'):
    print('Contact tag', name, env['res.partner.category'].search_count([('name', '=', name)]))
project = env['project.project'].search([('name', '=', 'TIGMI ARGANE — Projet ERP')], limit=1)
print('Project tasks:', env['project.task'].search_count([('project_id', '=', project.id)]))
for report, record in [
    ('coop_adherente.action_report_releve_adherente', env['coop.adherente'].search([], limit=1)),
    ('coop_export_lot.action_report_lot_tracabilite', env['stock.lot'].search([
        ('livraison_origine_ids', '!=', False),
    ], limit=1)),
]:
    if not record:
        raise ValueError('No example record for ' + report)
    data, kind = env['ir.actions.report']._render_qweb_pdf(report, res_ids=record.ids)
    if not data.startswith(b'%PDF'):
        raise ValueError('Invalid PDF for ' + report)
    print('PDF OK:', report, len(data), 'bytes', kind)
