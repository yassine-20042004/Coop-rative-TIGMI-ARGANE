# -*- coding: utf-8 -*-
"""
Script de seed de démonstration idempotent pour la Coopérative TIGMI ARGANE (base g1_tigmi).

Conçu pour être exécuté via `odoo shell` sur une base fraîche OU déjà initialisée :
- Étape 1 : Plan comptable marocain (l10n_ma), TVA 20 % locale & TVA 0 % export, taux EUR
- (Étapes suivantes ajoutées au fur et à mesure)
"""

from datetime import date


def _today_capped(env):
    """Retourne la date du jour plafonnée au 28/12/2026 pour éviter toute date future."""
    return min(date.today(), date(2026, 12, 28))


def setup_accounting(env):
    """Charge l10n_ma si nécessaire, vérifie MAD/EUR, TVA 20 % locale et 0 % export."""
    company = env.company
    maroc = env.ref('base.ma')

    mad = env['res.currency'].with_context(active_test=False).search([('name', '=', 'MAD')], limit=1)
    eur = env['res.currency'].with_context(active_test=False).search([('name', '=', 'EUR')], limit=1)
    if mad and not mad.active:
        mad.active = True
    if eur and not eur.active:
        eur.active = True

    company_vals = {}
    if company.country_id != maroc:
        company_vals['country_id'] = maroc.id
    if mad and company.currency_id != mad:
        company_vals['currency_id'] = mad.id
    if company_vals:
        company.write(company_vals)

    # Taux de change EUR/MAD réaliste (1 EUR = 10,80 MAD => rate = 1 / 10.80 EUR pour 1 MAD)
    if eur and mad:
        rate_date = date(2026, 10, 1)
        existing_rate = env['res.currency.rate'].search([
            ('currency_id', '=', eur.id),
            ('company_id', '=', company.id),
            ('name', '=', rate_date),
        ], limit=1)
        target_rate = 1.0 / 10.80
        if not existing_rate:
            env['res.currency.rate'].create({
                'currency_id': eur.id,
                'company_id': company.id,
                'name': rate_date,
                'rate': target_rate,
            })

    # Chargement du plan comptable marocain si aucun compte n'existe pour la société
    account_count = env['account.account'].search_count([('company_ids', 'in', company.id)])
    if account_count == 0 or not company.chart_template:
        print("[seed_demo] Chargement du plan comptable l10n_ma...")
        env['account.chart.template'].try_loading('ma', company=company, install_demo=False)
        # S'assurer que MAD reste la devise de la société
        if mad and company.currency_id != mad:
            company.currency_id = mad.id

    ct = env['account.chart.template'].with_company(company)

    # Taxe de vente locale : TVA 20 % (vat_out_20_80)
    tax_vat_20 = ct.ref('vat_out_20_80', raise_if_not_found=False)
    if not tax_vat_20:
        tax_vat_20 = env['account.tax'].with_context(active_test=False).search([
            ('company_id', '=', company.id),
            ('type_tax_use', '=', 'sale'),
            ('amount', '=', 20.0),
            ('active', '=', True),
        ], limit=1)
    if not tax_vat_20:
        raise RuntimeError("Taxe de vente TVA 20 % introuvable après chargement l10n_ma.")
    if not tax_vat_20.active:
        tax_vat_20.active = True

    if company.account_sale_tax_id != tax_vat_20:
        company.account_sale_tax_id = tax_vat_20.id

    # Affecter la TVA 20 % par défaut sur les produits finis vendus
    sold_products = env['product.product'].search([
        ('name', 'in', [
            "Huile d'argan cosmétique bio 100 ml",
            "Huile d'argan alimentaire bio 250 ml",
            "Amlou traditionnel bio (Pot 200 g)",
        ])
    ])
    for prod in sold_products:
        if tax_vat_20 not in prod.taxes_id:
            prod.product_tmpl_id.write({'taxes_id': [(6, 0, [tax_vat_20.id])]})

    # Taxe de vente export : TVA 0 % exonérée avec droit à déduction (CGI art. 92 — vat_out_0_40)
    tax_vat_0_export = ct.ref('vat_out_0_40', raise_if_not_found=False)
    if not tax_vat_0_export:
        tax_vat_0_export = env['account.tax'].with_context(active_test=False).search([
            ('company_id', '=', company.id),
            ('type_tax_use', '=', 'sale'),
            ('amount', '=', 0.0),
            ('name', 'ilike', '40'),
        ], limit=1)
    if not tax_vat_0_export:
        raise RuntimeError("Taxe de vente export TVA 0 % (vat_out_0_40) introuvable.")
    tax_vat_0_export.write({
        'active': True,
        'original_tax_ids': [(4, tax_vat_20.id)],
    })

    # Éviter que la position fiscale Maroc ne remappe la TVA 20 % vers 0 %
    fp_morocco = ct.ref('afpt_morocco', raise_if_not_found=False)
    if fp_morocco and tax_vat_0_export in fp_morocco.tax_ids:
        fp_morocco.write({'tax_ids': [(3, tax_vat_0_export.id)]})

    # Position fiscale export dédiée (TVA 0 % + comptes de ventes à l'étranger)
    FP = env['account.fiscal.position']
    fp_export = FP.search([
        ('name', '=', 'Exportation — TVA 0 % (Art. 92 CGI)'),
        ('company_id', '=', company.id),
    ], limit=1)
    if not fp_export:
        fp_export = FP.create({
            'name': 'Exportation — TVA 0 % (Art. 92 CGI)',
            'company_id': company.id,
            'auto_apply': False,
            'note': "Exonération de TVA à l'exportation avec droit à déduction (Article 92 du CGI).",
        })
    fp_export.write({'tax_ids': [(6, 0, [tax_vat_0_export.id])]})

    # Mapping comptes ventes Maroc -> Étranger (711100 -> 711300, 712110 -> 712210)
    Account = env['account.account']
    FPAccount = env['account.fiscal.position.account']
    for src_code, dest_code in (('711100', '711300'), ('712110', '712210')):
        src_acc = Account.search([('code', '=', src_code), ('company_ids', 'in', company.id)], limit=1)
        dest_acc = Account.search([('code', '=', dest_code), ('company_ids', 'in', company.id)], limit=1)
        if src_acc and dest_acc:
            exists = FPAccount.search([
                ('position_id', '=', fp_export.id),
                ('account_src_id', '=', src_acc.id),
            ], limit=1)
            if not exists:
                FPAccount.create({
                    'position_id': fp_export.id,
                    'account_src_id': src_acc.id,
                    'account_dest_id': dest_acc.id,
                })

    # Assigner la position fiscale export aux clients importateurs existants
    importateurs = env['res.partner'].search([
        ('customer_rank', '>', 0),
        ('country_id', '!=', False),
        ('country_id', '!=', maroc.id),
    ])
    if importateurs:
        importateurs.write({'property_account_position_id': fp_export.id})

    # Vérifications de cohérence
    if fp_morocco:
        mapped_local = fp_morocco.map_tax(tax_vat_20)
        assert mapped_local == tax_vat_20, f"Mapping local incorrect : {mapped_local.mapped('name')}"
    mapped_export = fp_export.map_tax(tax_vat_20)
    assert mapped_export == tax_vat_0_export, f"Mapping export incorrect : {mapped_export.mapped('name')}"

    converted = eur._convert(100.0, mad, company, _today_capped(env))
    print(
        f"[seed_demo] Comptabilité OK : chart={company.chart_template}, devise={company.currency_id.name}, "
        f"comptes={env['account.account'].search_count([('company_ids', 'in', company.id)])}, "
        f"taxes_actives={env['account.tax'].search_count([('company_id', '=', company.id)])}, "
        f"local={tax_vat_20.name} ({tax_vat_20.amount}%), export={tax_vat_0_export.name} ({tax_vat_0_export.amount}%), "
        f"100 EUR = {converted:.2f} MAD"
    )
    return {
        'tax_vat_20': tax_vat_20,
        'tax_vat_0_export': tax_vat_0_export,
        'fp_export': fp_export,
        'fp_morocco': fp_morocco,
        'mad': mad,
        'eur': eur,
    }


def seed_adherentes(env):
    """Atteint 20 adhérentes marocaines réalistes (idempotent par CIN)."""
    Adherente = env['coop.adherente']
    specs = [
        ('Lalla Rachida TAZI', 'EE601201', 'Ounagha', '0666-102030', date(2023, 9, 12), True),
        ('Malika BOUDERBALA', 'EE602202', 'Had Draa', '0667-203040', date(2023, 11, 4), True),
        ('Souad EL IDRISSI', 'EE603203', 'Tafedna', '0668-304050', date(2024, 1, 18), True),
        ('Naima CHERKAOUI', 'EE604204', 'Akermoud', '0669-405060', date(2024, 2, 25), True),
        ('Habiba BENJELLOUN', 'EE605205', 'Korimate', '0670-506070', date(2024, 6, 9), True),
        ('Zineb OUAZZANI', 'EE606206', 'Meskala', '0671-607080', date(2024, 7, 14), True),
        ('Safia AIT MOUSSA', 'EE607207', 'Ait Daoud', '0672-708090', date(2024, 8, 21), True),
        ('Latifa BERRADA', 'EE608208', 'Sidi Ishaq', '0673-809010', date(2024, 10, 3), True),
        ('Hanane EL ALAMI', 'EE609209', 'Imgrade', '0674-901020', date(2025, 2, 11), True),
        ('Samira OUCHENE', 'EE610210', 'Bizdad', '0675-112244', date(2025, 3, 27), True),
        ('Rkia AIT LAHCEN', 'EE611211', 'Tidzi', '0676-223355', date(2025, 5, 19), True),
        ('Halima BOUSSETTA', 'EE612212', 'Smimou', '0677-334466', date(2025, 6, 8), True),
        ('Karima TAHIRI', 'EE613213', 'Tamanar', '0678-445577', date(2025, 9, 15), True),
        ('Bouchra EL FASSI', 'EE614214', 'Ida Ougourd', '0679-556688', date(2026, 1, 10), True),
        ('Najat AMZIL', 'EE615215', 'Sidi Kaouki', '0660-667799', date(2026, 3, 2), True),
    ]
    created = 0
    for name, cin, douar, phone, d_adh, cot in specs:
        if not Adherente.search([('cin', '=', cin)], limit=1):
            Adherente.create({
                'name': name,
                'cin': cin,
                'douar': douar,
                'phone': phone,
                'date_adhesion': d_adh,
                'cotisation_payee': cot,
            })
            created += 1
    total = Adherente.search_count([])
    cotisees = Adherente.search_count([('cotisation_payee', '=', True)])
    print(f"[seed_demo] Adhérentes OK : créées={created}, total={total}, cotisées={cotisees}")
    return Adherente.search([], order='id asc')


def seed_livraisons(env):
    """Atteint 150 livraisons réalistes (oct-déc 2026, sans date future) via action_valider/action_payer."""
    Livraison = env['coop.livraison']
    cotisees = env['coop.adherente'].search([('cotisation_payee', '=', True)], order='id asc')
    if not cotisees:
        raise RuntimeError("Aucune adhérente cotisée trouvée.")

    today = _today_capped(env)
    max_dec_day = min(27, today.day) if (today.year == 2026 and today.month == 12) else 27

    # 144 nouvelles livraisons + 6 existantes = 150 livraisons au total
    # Répartition : 55 en octobre (payées), 50 en novembre (mix payées/validées), 39 en décembre (mix validées/brouillon)
    month_specs = [
        (10, 55, 31),
        (11, 50, 30),
        (12, 39, max_dec_day),
    ]
    qualites_cycle = ('A', 'A', 'A', 'A', 'A', 'B', 'B', 'B', 'C', 'C')  # 50% A, 30% B, 20% C
    first_13_ids = set(cotisees[:13].ids)

    idx = 0
    created = 0
    to_pay_oct = Livraison.browse()
    to_pay_nov = Livraison.browse()

    for month, count, last_day in month_specs:
        for i in range(count):
            idx += 1
            marker = f"[SEED-LIV-{idx:03d}]"
            if Livraison.search([('notes', 'ilike', marker)], limit=1):
                continue

            adh = cotisees[(i + month) % len(cotisees)]
            day = 1 + ((i * 7 + month * 3) % last_day)
            liv_date = date(2026, month, day)
            if liv_date > today:
                liv_date = today
            qualite = qualites_cycle[(i * 3 + month) % len(qualites_cycle)]
            poids = round(18.0 + ((idx * 13) % 47) + ((idx % 4) * 0.25), 2)

            liv = Livraison.create({
                'adherente_id': adh.id,
                'date': liv_date,
                'qualite': qualite,
                'poids': poids,
                'notes': f"Collecte terrain {adh.douar or 'Essaouira'} {marker}",
            })
            if not liv.bareme_id or liv.prix_kg <= 0:
                raise RuntimeError(f"Barème introuvable pour {marker} (qualité {qualite}, date {liv_date}).")
            created += 1

            if month == 10:
                liv.action_valider()
                to_pay_oct |= liv
            elif month == 11:
                liv.action_valider()
                if adh.id in first_13_ids:
                    to_pay_nov |= liv
            else:  # décembre
                if i < 24:
                    liv.action_valider()

    if to_pay_oct:
        to_pay_oct.action_payer()
    if to_pay_nov:
        to_pay_nov.action_payer()

    all_liv = Livraison.search([])
    states = {s: Livraison.search_count([('state', '=', s)]) for s in ('draft', 'validated', 'paid')}
    quals = {q: Livraison.search_count([('qualite', '=', q)]) for q in ('A', 'B', 'C')}
    dates = all_liv.mapped('date')
    future_count = sum(1 for d in dates if d > today)
    assert future_count == 0, f"{future_count} livraison(s) ont une date future !"
    print(
        f"[seed_demo] Livraisons OK : créées={created}, total={len(all_liv)}, "
        f"états={states}, qualités={quals}, dates={min(dates)}..{max(dates)}"
    )
    return all_liv


def run_seed(env):
    setup_accounting(env)
    seed_adherentes(env)
    seed_livraisons(env)
    env.cr.commit()
    print("SEED_DEMO_STEP4_OK")


run_seed(env)
