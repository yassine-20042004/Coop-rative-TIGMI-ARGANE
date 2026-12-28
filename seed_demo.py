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


def _get_or_create_lot(env, name, product, vals=None):
    Lot = env['stock.lot']
    lot = Lot.search([
        ('name', '=', name),
        ('product_id', '=', product.id),
        ('company_id', '=', env.company.id),
    ], limit=1)
    if not lot:
        data = {
            'name': name,
            'product_id': product.id,
            'company_id': env.company.id,
        }
        if vals:
            data.update(vals)
        lot = Lot.create(data)
    return lot


def _set_initial_stock(env, product, location, qty, lot=None):
    """Applique un ajustement d'inventaire positif idempotent."""
    Quant = env['stock.quant'].with_context(inventory_mode=True)
    domain = [('product_id', '=', product.id), ('location_id', '=', location.id)]
    if lot:
        domain.append(('lot_id', '=', lot.id))
    else:
        domain.append(('lot_id', '=', False))
    quant = Quant.search(domain, limit=1)
    if quant and quant.quantity >= qty:
        return quant
    vals = {
        'product_id': product.id,
        'location_id': location.id,
        'inventory_quantity': qty,
    }
    if lot:
        vals['lot_id'] = lot.id
    if quant:
        quant.inventory_quantity = qty
    else:
        quant = Quant.create(vals)
    quant.action_apply_inventory()
    return quant


def _get_product(env, name):
    prod = env['product.product'].search([('name', '=', name)], limit=1)
    if not prod:
        raise RuntimeError(f"Produit introuvable : {name}")
    return prod


def _get_bom(env, code):
    bom = env['mrp.bom'].search([('code', '=', code)], limit=1)
    if not bom:
        raise RuntimeError(f"Nomenclature introuvable : {code}")
    return bom


def _run_manufacturing_order(env, origin, bom, product, qty, target_lot, stock_loc, raw_lot_map=None):
    """Crée, confirme, assigne les lots composants et termine un ordre de fabrication."""
    Production = env['mrp.production']
    mo = Production.search([('origin', '=', origin), ('company_id', '=', env.company.id)], limit=1)
    if mo and mo.state == 'done':
        return mo

    if not mo:
        mo = Production.create({
            'origin': origin,
            'product_id': product.id,
            'product_qty': qty,
            'product_uom_id': product.uom_id.id,
            'bom_id': bom.id,
            'location_src_id': stock_loc.id,
            'location_dest_id': stock_loc.id,
            'company_id': env.company.id,
        })
    if mo.state == 'draft':
        mo.action_confirm()

    mo.write({
        'lot_producing_ids': [(6, 0, [target_lot.id])],
        'qty_producing': qty,
    })
    mo.action_assign()

    # Forcer les lots composants voulus pour assurer une traçabilité exacte
    raw_lot_map = raw_lot_map or {}
    for move in mo.move_raw_ids.filtered(lambda m: m.state not in ('done', 'cancel')):
        comp_lot = raw_lot_map.get(move.product_id.id)
        if comp_lot:
            move.move_line_ids.unlink()
            env['stock.move.line'].create({
                'move_id': move.id,
                'product_id': move.product_id.id,
                'product_uom_id': move.product_uom.id,
                'location_id': move.location_id.id,
                'location_dest_id': move.location_dest_id.id,
                'lot_id': comp_lot.id,
                'quantity': move.product_uom_qty,
                'picked': True,
            })
            move.picked = True
        else:
            if move.move_line_ids:
                for ml in move.move_line_ids:
                    ml.picked = True
                if sum(move.move_line_ids.mapped('quantity')) < move.product_uom_qty:
                    move.quantity = move.product_uom_qty
            else:
                move.quantity = move.product_uom_qty
            move.picked = True

    res = mo.with_context(skip_backorder=True, skip_immediate=True).button_mark_done()
    if isinstance(res, dict):
        raise RuntimeError(f"button_mark_done a retourné une action inattendue pour {origin}: {res}")
    if mo.state != 'done':
        raise RuntimeError(f"L'OF {origin} n'est pas terminé (state={mo.state}).")
    return mo


def seed_stock_and_mos(env):
    """Crée les stocks initiaux cohérents et exécute la chaîne d'OF (noix -> huile vrac -> flacons/amlou)."""
    company = env.company
    warehouse = env['stock.warehouse'].search([('company_id', '=', company.id)], limit=1)
    stock_loc = warehouse.lot_stock_id if warehouse else env.ref('stock.stock_location_stock')

    p_noix = _get_product(env, "Noix d'argan concassées (Qualité Bio)")
    p_amandes = _get_product(env, "Amandes grillées du Souss")
    p_miel = _get_product(env, "Miel de thym de l'Atlas")
    p_huile_vrac = _get_product(env, "Huile d'argan bio en vrac")
    p_flacon_100 = _get_product(env, "Flacon verre ambré 100 ml (vide)")
    p_flacon_250 = _get_product(env, "Flacon verre ambré 250 ml (vide)")
    p_pot_200 = _get_product(env, "Pot en verre 200 g (vide)")
    p_etiquette = _get_product(env, "Étiquette Tigmi Argane Bio")
    p_carton = _get_product(env, "Carton d'expédition export (12 unités)")
    p_huile_100 = _get_product(env, "Huile d'argan cosmétique bio 100 ml")
    p_huile_250 = _get_product(env, "Huile d'argan alimentaire bio 250 ml")
    p_amlou = _get_product(env, "Amlou traditionnel bio (Pot 200 g)")

    bom_vrac = _get_bom(env, 'BOM-PRESSAGE-VRAC')
    bom_250 = _get_bom(env, 'BOM-FLACON-250ML')
    bom_100 = _get_bom(env, 'BOM-FLACON-100ML')
    bom_amlou = _get_bom(env, 'BOM-AMLOU-200G')

    Livraison = env['coop.livraison']
    liv_oct = Livraison.search([
        ('state', 'in', ('validated', 'paid')),
        ('date', '>=', date(2026, 10, 1)),
        ('date', '<=', date(2026, 10, 31)),
    ], order='date asc, id asc', limit=8)
    liv_nov = Livraison.search([
        ('state', 'in', ('validated', 'paid')),
        ('date', '>=', date(2026, 11, 1)),
        ('date', '<=', date(2026, 11, 30)),
    ], order='date asc, id asc', limit=8)

    lot_noix_oct = _get_or_create_lot(env, 'LOT-NOIX-2026-OCT', p_noix, {
        'livraison_origine_ids': [(6, 0, liv_oct.ids)],
    })
    lot_noix_nov = _get_or_create_lot(env, 'LOT-NOIX-2026-NOV', p_noix, {
        'livraison_origine_ids': [(6, 0, liv_nov.ids)],
    })
    lot_amandes = _get_or_create_lot(env, 'LOT-AMANDES-2026-001', p_amandes)
    lot_miel = _get_or_create_lot(env, 'LOT-MIEL-2026-001', p_miel)

    lot_vrac_1 = _get_or_create_lot(env, 'LOT-VRAC-2026-001', p_huile_vrac)
    lot_vrac_2 = _get_or_create_lot(env, 'LOT-VRAC-2026-002', p_huile_vrac)

    lot_001 = _get_or_create_lot(env, 'LOT-TIGMI-2026-001', p_huile_250)
    lot_002 = _get_or_create_lot(env, 'LOT-TIGMI-2026-002', p_huile_100)
    lot_003 = _get_or_create_lot(env, 'LOT-TIGMI-2026-003', p_huile_100)
    lot_004 = _get_or_create_lot(env, 'LOT-TIGMI-2026-004', p_huile_250)
    lot_005 = _get_or_create_lot(env, 'LOT-TIGMI-2026-005', p_amlou)

    # Ajustements de stocks initiaux (une seule fois, avant les OF)
    ICP = env['ir.config_parameter'].sudo()
    if ICP.get_param('coop_tigmi.seed_stock_init') != '1':
        _set_initial_stock(env, p_noix, stock_loc, 250.0, lot=lot_noix_oct)
        _set_initial_stock(env, p_noix, stock_loc, 250.0, lot=lot_noix_nov)
        _set_initial_stock(env, p_amandes, stock_loc, 40.0, lot=lot_amandes)
        _set_initial_stock(env, p_miel, stock_loc, 15.0, lot=lot_miel)
        _set_initial_stock(env, p_flacon_100, stock_loc, 400.0)
        _set_initial_stock(env, p_flacon_250, stock_loc, 400.0)
        _set_initial_stock(env, p_pot_200, stock_loc, 300.0)
        _set_initial_stock(env, p_etiquette, stock_loc, 1000.0)
        _set_initial_stock(env, p_carton, stock_loc, 100.0)
        ICP.set_param('coop_tigmi.seed_stock_init', '1')

    # Phase 1 : Pressage (noix -> huile en vrac)
    mo_vrac_1 = _run_manufacturing_order(
        env, 'SEED-OF-VRAC-001', bom_vrac, p_huile_vrac, 60.0, lot_vrac_1, stock_loc,
        raw_lot_map={p_noix.id: lot_noix_oct},
    )
    mo_vrac_2 = _run_manufacturing_order(
        env, 'SEED-OF-VRAC-002', bom_vrac, p_huile_vrac, 60.0, lot_vrac_2, stock_loc,
        raw_lot_map={p_noix.id: lot_noix_nov},
    )

    # Phase 2 : Conditionnement / Produits finis (huile vrac -> flacons & amlou)
    mo_001 = _run_manufacturing_order(
        env, 'SEED-OF-FINI-001', bom_250, p_huile_250, 120.0, lot_001, stock_loc,
        raw_lot_map={p_huile_vrac.id: lot_vrac_1},
    )
    mo_002 = _run_manufacturing_order(
        env, 'SEED-OF-FINI-002', bom_100, p_huile_100, 80.0, lot_002, stock_loc,
        raw_lot_map={p_huile_vrac.id: lot_vrac_1},
    )
    mo_003 = _run_manufacturing_order(
        env, 'SEED-OF-FINI-003', bom_100, p_huile_100, 200.0, lot_003, stock_loc,
        raw_lot_map={p_huile_vrac.id: lot_vrac_1},
    )
    mo_004 = _run_manufacturing_order(
        env, 'SEED-OF-FINI-004', bom_250, p_huile_250, 160.0, lot_004, stock_loc,
        raw_lot_map={p_huile_vrac.id: lot_vrac_2},
    )
    mo_005 = _run_manufacturing_order(
        env, 'SEED-OF-FINI-005', bom_amlou, p_amlou, 180.0, lot_005, stock_loc,
        raw_lot_map={
            p_huile_vrac.id: lot_vrac_2,
            p_amandes.id: lot_amandes,
            p_miel.id: lot_miel,
        },
    )

    # Vérifier aucun stock négatif dans l'emplacement principal
    neg_quants = env['stock.quant'].search([
        ('location_id', '=', stock_loc.id),
        ('quantity', '<', 0),
    ])
    assert not neg_quants, f"Stock négatif détecté : {[(q.product_id.name, q.quantity) for q in neg_quants]}"

    mos = [mo_vrac_1, mo_vrac_2, mo_001, mo_002, mo_003, mo_004, mo_005]
    print(
        f"[seed_demo] OF terminés OK : count={len(mos)}, "
        f"done={sum(1 for m in mos if m.state == 'done')}, "
        f"stocks_finis={{001:{lot_001.product_qty}, 002:{lot_002.product_qty}, "
        f"003:{lot_003.product_qty}, 004:{lot_004.product_qty}, 005:{lot_005.product_qty}}}"
    )
    return {
        'lot_vrac_1': lot_vrac_1, 'lot_vrac_2': lot_vrac_2,
        'lot_001': lot_001, 'lot_002': lot_002, 'lot_003': lot_003,
        'lot_004': lot_004, 'lot_005': lot_005,
        'mos': mos,
    }


def seed_lots_and_analyses(env, lots_info):
    """Complète les 5 lots finis avec traçabilité (OF -> livraisons), certificat bio et analyses labo."""
    Analyse = env['coop.analyse']

    # 1. Propager la traçabilité via action_proposer_livraisons() (utilise le correctif lot_producing_ids)
    for vrac_lot in (lots_info['lot_vrac_1'], lots_info['lot_vrac_2']):
        if not vrac_lot.livraison_origine_ids:
            vrac_lot.action_proposer_livraisons()

    lot_001 = lots_info['lot_001']
    lot_002 = lots_info['lot_002']
    lot_003 = lots_info['lot_003']
    lot_004 = lots_info['lot_004']
    lot_005 = lots_info['lot_005']

    for lot in (lot_001, lot_002, lot_003, lot_004, lot_005):
        lot.action_proposer_livraisons()

    # 2. Configurer les certificats bio et analyses pour les lots 003, 004, 005
    # (001 est déjà conforme/prêt, 002 doit RESTER non conforme)
    specs = [
        (
            lot_003, env.ref('base.fr'), 'MA-BIO-2026-0168', date(2026, 11, 18),
            'LOARC Casablanca', date(2026, 11, 20), 0.38, 5.4,
            "Lot cosmétique conforme aux normes export UE.",
        ),
        (
            lot_004, env.ref('base.de'), 'MA-BIO-2026-0174', date(2026, 11, 25),
            'Laboratoire Agréé Agadir', date(2026, 11, 27), 0.52, 7.1,
            "Lot alimentaire conforme aux normes export UE.",
        ),
        (
            lot_005, env.ref('base.be'), 'MA-BIO-2026-0181', date(2026, 12, 5),
            'LOARC Casablanca', date(2026, 12, 8), 0.41, 6.0,
            "Lot amlou bio conforme aux normes export UE.",
        ),
    ]
    for lot, country, cert_num, cert_date, labo, ana_date, acidite, peroxyde, remark in specs:
        vals = {}
        if not lot.pays_destination_id:
            vals['pays_destination_id'] = country.id
        if not lot.certificat_bio_num:
            vals['certificat_bio_num'] = cert_num
        if not lot.certificat_bio_date:
            vals['certificat_bio_date'] = cert_date
        if vals:
            lot.write(vals)

        existing_ana = Analyse.search([
            ('lot_id', '=', lot.id),
            ('laboratoire', '=', labo),
            ('date', '=', ana_date),
        ], limit=1)
        if not existing_ana:
            existing_ana = Analyse.create({
                'lot_id': lot.id,
                'laboratoire': labo,
                'date': ana_date,
                'acidite': acidite,
                'indice_peroxyde': peroxyde,
                'state': 'draft',
                'remarques': remark,
            })
        if existing_ana.state != 'done':
            existing_ana.action_valider()

        if lot.export_state == 'draft':
            lot.action_mark_ready()

    # Vérifications strictes
    finished_lots = [lot_001, lot_002, lot_003, lot_004, lot_005]
    for lot in finished_lots:
        assert lot.livraison_origine_ids, f"Lot {lot.name} sans livraison d'origine !"
        assert lot.certificat_bio_num and lot.certificat_bio_date, f"Lot {lot.name} sans certificat bio !"
        assert lot.analyse_ids, f"Lot {lot.name} sans analyse !"
    assert lot_002.resultat_analyse == 'non_conforme', "LOT-TIGMI-2026-002 doit rester non conforme !"
    for lot in (lot_001, lot_003, lot_004, lot_005):
        assert lot.resultat_analyse == 'conforme', f"Lot {lot.name} devrait être conforme !"

    summary = [
        (l.name, l.resultat_analyse, l.export_state, len(l.livraison_origine_ids), len(l.adherente_origine_ids))
        for l in finished_lots
    ]
    print(f"[seed_demo] Lots finis OK : {summary}")


def _get_or_create_customer(env, name, vals):
    Partner = env['res.partner']
    p = Partner.search([('name', '=', name)], limit=1)
    if not p:
        p = Partner.create({'name': name, 'is_company': True, 'customer_rank': 1, **vals})
    else:
        p.write({k: v for k, v in vals.items() if k in ('property_product_pricelist', 'property_account_position_id', 'property_payment_term_id')})
    return p


def seed_sales_and_deliveries(env, acc_info, lots_info):
    """Crée, confirme et livre 10 commandes clients (7 locales MAD TVA 20% + 3 export EUR TVA 0%)."""
    company = env.company
    maroc = env.ref('base.ma')
    pl_mad = env['product.pricelist'].search([('name', '=', 'Tarif Boutique (MAD)')], limit=1)
    pl_eur = env['product.pricelist'].search([('name', '=', 'Tarif Export (EUR)')], limit=1)
    pt_export = env['account.payment.term'].search([('name', '=', 'Export 30 jours net')], limit=1)
    if not pl_mad or not pl_eur:
        raise RuntimeError("Listes de prix 'Tarif Boutique (MAD)' / 'Tarif Export (EUR)' introuvables.")

    fp_export = acc_info['fp_export']
    fp_morocco = acc_info['fp_morocco']
    tax_20 = acc_info['tax_vat_20']
    tax_0 = acc_info['tax_vat_0_export']

    # Clients locaux et export (les 2 importateurs DE/FR et la Boutique Médina existent déjà)
    c_boutique = _get_or_create_customer(env, 'Boutique Médina Essaouira', {
        'city': 'Essaouira', 'country_id': maroc.id, 'email': 'boutique@tigmi-argane.ma',
        'property_product_pricelist': pl_mad.id,
        'property_account_position_id': fp_morocco.id if fp_morocco else False,
    })
    c_gueliz = _get_or_create_customer(env, 'Épicerie Fine Guéliz Marrakech', {
        'city': 'Marrakech', 'country_id': maroc.id, 'email': 'commandes@gueliz-fine.ma',
        'property_product_pricelist': pl_mad.id,
        'property_account_position_id': fp_morocco.id if fp_morocco else False,
    })
    c_mogador = _get_or_create_customer(env, 'Riad & Spa Mogador', {
        'city': 'Essaouira', 'country_id': maroc.id, 'email': 'spa@riad-mogador.ma',
        'property_product_pricelist': pl_mad.id,
        'property_account_position_id': fp_morocco.id if fp_morocco else False,
    })
    c_anfa = _get_or_create_customer(env, 'Comptoir Bio Anfa Casablanca', {
        'city': 'Casablanca', 'country_id': maroc.id, 'email': 'achats@comptoir-anfa.ma',
        'property_product_pricelist': pl_mad.id,
        'property_account_position_id': fp_morocco.id if fp_morocco else False,
    })
    c_rabat = _get_or_create_customer(env, 'Maison du Terroir Rabat', {
        'city': 'Rabat', 'country_id': maroc.id, 'email': 'contact@terroir-rabat.ma',
        'property_product_pricelist': pl_mad.id,
        'property_account_position_id': fp_morocco.id if fp_morocco else False,
    })

    c_bionatur = _get_or_create_customer(env, 'BioNatur GmbH (Importateur Berlin)', {
        'city': 'Berlin', 'country_id': env.ref('base.de').id, 'email': 'import@bionatur.de',
        'property_product_pricelist': pl_eur.id,
        'property_payment_term_id': pt_export.id if pt_export else False,
        'property_account_position_id': fp_export.id,
    })
    c_orientale = _get_or_create_customer(env, 'Maison Orientale SAS (Importateur Lyon)', {
        'city': 'Lyon', 'country_id': env.ref('base.fr').id, 'email': 'achats@maison-orientale.fr',
        'property_product_pricelist': pl_eur.id,
        'property_payment_term_id': pt_export.id if pt_export else False,
        'property_account_position_id': fp_export.id,
    })
    c_argania = _get_or_create_customer(env, 'Argania Organic BV (Importateur Bruxelles)', {
        'city': 'Bruxelles', 'country_id': env.ref('base.be').id, 'email': 'orders@argania-organic.be',
        'property_product_pricelist': pl_eur.id,
        'property_payment_term_id': pt_export.id if pt_export else False,
        'property_account_position_id': fp_export.id,
    })

    p_huile_100 = _get_product(env, "Huile d'argan cosmétique bio 100 ml")
    p_huile_250 = _get_product(env, "Huile d'argan alimentaire bio 250 ml")
    p_amlou = _get_product(env, "Amlou traditionnel bio (Pot 200 g)")

    lot_001 = lots_info['lot_001']
    lot_003 = lots_info['lot_003']
    lot_004 = lots_info['lot_004']
    lot_005 = lots_info['lot_005']

    # (ref, partner, is_export, order_date, [(product, qty, price_unit, lot)])
    so_specs = [
        ('SEED-SO-LOC-01', c_boutique, False, date(2026, 11, 20), [
            (p_huile_250, 15.0, 260.0, lot_001),
            (p_amlou, 15.0, 130.0, lot_005),
        ]),
        ('SEED-SO-LOC-02', c_gueliz, False, date(2026, 11, 24), [
            (p_huile_100, 20.0, 190.0, lot_003),
        ]),
        ('SEED-SO-LOC-03', c_mogador, False, date(2026, 11, 28), [
            (p_huile_250, 15.0, 260.0, lot_004),
            (p_amlou, 15.0, 130.0, lot_005),
        ]),
        ('SEED-SO-LOC-04', c_anfa, False, date(2026, 12, 2), [
            (p_huile_250, 20.0, 260.0, lot_001),
        ]),
        ('SEED-SO-LOC-05', c_rabat, False, date(2026, 12, 6), [
            (p_huile_100, 15.0, 190.0, lot_003),
            (p_amlou, 20.0, 130.0, lot_005),
        ]),
        ('SEED-SO-LOC-06', c_boutique, False, date(2026, 12, 12), [
            (p_huile_250, 20.0, 260.0, lot_004),
        ]),
        ('SEED-SO-LOC-07', c_gueliz, False, date(2026, 12, 16), [
            (p_huile_100, 15.0, 190.0, lot_003),
            (p_amlou, 15.0, 130.0, lot_005),
        ]),
        # 3 commandes EXPORT en EUR (lots conformes et certifiés bio uniquement)
        ('SEED-SO-EXP-01', c_bionatur, True, date(2026, 11, 22), [
            (p_huile_250, 60.0, 25.0, lot_001),
            (p_huile_100, 40.0, 18.0, lot_003),
        ]),
        ('SEED-SO-EXP-02', c_orientale, True, date(2026, 12, 4), [
            (p_huile_100, 60.0, 18.0, lot_003),
            (p_huile_250, 50.0, 25.0, lot_004),
        ]),
        ('SEED-SO-EXP-03', c_argania, True, date(2026, 12, 14), [
            (p_amlou, 60.0, 12.5, lot_005),
            (p_huile_250, 40.0, 25.0, lot_004),
        ]),
    ]

    SaleOrder = env['sale.order']
    orders = []
    for ref, partner, is_export, o_date, lines in so_specs:
        expected_tax = tax_0 if is_export else tax_20
        pl = pl_eur if is_export else pl_mad
        fp = fp_export if is_export else fp_morocco

        so = SaleOrder.search([('client_order_ref', '=', ref), ('company_id', '=', company.id)], limit=1)
        if not so:
            order_lines = []
            for prod, qty, price_unit, _lot in lines:
                order_lines.append((0, 0, {
                    'product_id': prod.id,
                    'product_uom_qty': qty,
                    'price_unit': price_unit,
                    'tax_ids': [(6, 0, [expected_tax.id])],
                }))
            so = SaleOrder.create({
                'partner_id': partner.id,
                'client_order_ref': ref,
                'date_order': f"{o_date.isoformat()} 10:00:00",
                'pricelist_id': pl.id,
                'fiscal_position_id': fp.id if fp else False,
                'payment_term_id': pt_export.id if (is_export and pt_export) else False,
                'company_id': company.id,
                'order_line': order_lines,
            })

        # Vérifier la cohérence des taxes
        for line in so.order_line.filtered(lambda l: not l.display_type):
            if line.tax_ids != expected_tax:
                line.write({'tax_ids': [(6, 0, [expected_tax.id])]})

        if so.state in ('draft', 'sent'):
            so.action_confirm()

        # Assigner les lots conformes voulus et valider les livraisons
        lot_by_product_and_qty = {}
        for prod, qty, _price, lot in lines:
            lot_by_product_and_qty[(prod.id, qty)] = lot
            assert lot.resultat_analyse == 'conforme', f"Tentative d'expédition d'un lot non conforme : {lot.name}"

        for picking in so.picking_ids.filtered(lambda p: p.picking_type_code == 'outgoing' and p.state not in ('done', 'cancel')):
            picking.action_assign()
            for move in picking.move_ids.filtered(lambda m: m.state not in ('done', 'cancel')):
                target_lot = lot_by_product_and_qty.get((move.product_id.id, move.product_uom_qty))
                if not target_lot:
                    matches = [l for (pid, _q), l in lot_by_product_and_qty.items() if pid == move.product_id.id]
                    target_lot = matches[0] if matches else None
                if not target_lot:
                    raise RuntimeError(f"Lot cible introuvable pour {ref} / {move.product_id.name}")
                move.move_line_ids.unlink()
                env['stock.move.line'].create({
                    'move_id': move.id,
                    'picking_id': picking.id,
                    'product_id': move.product_id.id,
                    'product_uom_id': move.product_uom.id,
                    'location_id': move.location_id.id,
                    'location_dest_id': move.location_dest_id.id,
                    'lot_id': target_lot.id,
                    'quantity': move.product_uom_qty,
                    'picked': True,
                })
                move.picked = True
            res = picking.with_context(skip_backorder=True, skip_sms=True).button_validate()
            if isinstance(res, dict):
                raise RuntimeError(f"button_validate a retourné une action inattendue pour {picking.name}: {res}")
            assert picking.state == 'done', f"Bon de livraison {picking.name} non validé ({picking.state})"

        orders.append((so, is_export, o_date))

    # Passer les lots exportés au statut 'exported'
    for lot in (lot_001, lot_003, lot_004, lot_005):
        if lot.export_state == 'ready':
            lot.action_mark_exported()

    all_so = SaleOrder.search([('company_id', '=', company.id)])
    export_so = all_so.filtered(lambda s: s.currency_id.name == 'EUR')
    done_pickings = all_so.mapped('picking_ids').filtered(lambda p: p.picking_type_code == 'outgoing' and p.state == 'done')
    print(
        f"[seed_demo] Commandes OK : total={len(all_so)}, confirmées={len(all_so.filtered(lambda s: s.state == 'sale'))}, "
        f"export_EUR={len(export_so)}, BL_livrés={len(done_pickings)}, "
        f"lots_exportés={[l.name for l in (lot_001, lot_003, lot_004, lot_005) if l.export_state == 'exported']}"
    )
    return orders


def seed_invoices_and_payments(env, acc_info, orders):
    """Génère et valide les factures clients (TVA 20 % local, 0 % export) et enregistre des paiements."""
    from datetime import timedelta

    company = env.company
    today = _today_capped(env)
    tax_20 = acc_info['tax_vat_20']
    tax_0 = acc_info['tax_vat_0_export']

    bank_journal = env['account.journal'].search([
        ('company_id', '=', company.id),
        ('type', '=', 'bank'),
    ], limit=1)
    if not bank_journal:
        raise RuntimeError("Journal de banque introuvable.")

    # Payer les 5 premières commandes locales et les 2 premières commandes export (laisser 2 locales + 1 export impayées)
    refs_to_pay = {
        'SEED-SO-LOC-01', 'SEED-SO-LOC-02', 'SEED-SO-LOC-03', 'SEED-SO-LOC-04', 'SEED-SO-LOC-05',
        'SEED-SO-EXP-01', 'SEED-SO-EXP-02',
    }

    invoices_all = env['account.move']
    for so, is_export, o_date in orders:
        inv = so.invoice_ids.filtered(lambda m: m.move_type == 'out_invoice' and m.state != 'cancel')[:1]
        inv_date = min(o_date + timedelta(days=2), today)
        expected_tax = tax_0 if is_export else tax_20

        if not inv:
            inv = so._create_invoices()
            if len(inv) > 1:
                inv = inv[:1]
            inv.write({'invoice_date': inv_date})

        if inv.state == 'draft':
            # S'assurer de la taxe exacte avant validation
            for line in inv.invoice_line_ids.filtered(lambda l: l.display_type == 'product'):
                if line.tax_ids != expected_tax:
                    line.write({'tax_ids': [(6, 0, [expected_tax.id])]})
            inv.action_post()

        assert inv.state == 'posted', f"Facture {inv.name} non validée ({inv.state})."
        if is_export:
            assert inv.currency_id.name == 'EUR', f"Facture export {inv.name} pas en EUR !"
            assert abs(inv.amount_tax) < 0.01, f"Facture export {inv.name} doit avoir TVA 0 % (trouvé {inv.amount_tax})."
        else:
            assert inv.currency_id.name == 'MAD', f"Facture locale {inv.name} pas en MAD !"
            expected_tva = round(inv.amount_untaxed * 0.20, 2)
            assert abs(inv.amount_tax - expected_tva) <= 0.05, (
                f"Facture locale {inv.name} TVA incohérente ({inv.amount_tax} vs {expected_tva})."
            )

        if so.client_order_ref in refs_to_pay and inv.payment_state == 'not_paid':
            pay_date = min(inv_date + timedelta(days=5), today)
            wizard = env['account.payment.register'].with_context(
                active_model='account.move',
                active_ids=inv.ids,
                dont_redirect_to_payments=True,
            ).create({
                'payment_date': pay_date,
                'journal_id': bank_journal.id,
            })
            wizard.action_create_payments()

        invoices_all |= inv

    posted = env['account.move'].search([
        ('company_id', '=', company.id),
        ('move_type', '=', 'out_invoice'),
        ('state', '=', 'posted'),
    ])
    paid_count = len(posted.filtered(lambda m: m.payment_state in ('paid', 'in_payment')))
    export_inv = posted.filtered(lambda m: m.currency_id.name == 'EUR')
    print(
        f"[seed_demo] Factures OK : validées={len(posted)}, export_EUR={len(export_inv)}, "
        f"payées/en_paiement={paid_count}, impayées={len(posted) - paid_count}"
    )
    return invoices_all


def run_seed(env):
    acc_info = setup_accounting(env)
    seed_adherentes(env)
    seed_livraisons(env)
    lots_info = seed_stock_and_mos(env)
    seed_lots_and_analyses(env, lots_info)
    orders = seed_sales_and_deliveries(env, acc_info, lots_info)
    seed_invoices_and_payments(env, acc_info, orders)
    env['ir.config_parameter'].sudo().set_param('coop_tigmi.demo_seed_complete', '1')
    env.cr.commit()
    print("SEED_DEMO_COMPLETE_OK")


run_seed(env)
