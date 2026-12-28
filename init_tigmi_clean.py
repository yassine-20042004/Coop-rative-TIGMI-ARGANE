# -*- coding: utf-8 -*-
"""
Initialisation propre de la base g1_tigmi pour la Coopérative TIGMI ARGANE (Essaouira) :
- Société Coopérative TIGMI ARGANE (Maroc, devise MAD, langue fr_FR)
- 4 applications standard : stock (+ product_expiry), mrp, purchase, sale_management
- 5 utilisateurs acteurs (Présidente, Collecte, Production, Commerciale export, Adhérente portail)
- Données réalistes du secteur huile d'argan / amlou (zéro donnée de démo meubles/USD)
"""

from datetime import date, timedelta

# ---------------------------------------------------------------------------
# 1. Langue française & Socle commun (Société Maroc + Devise MAD)
# ---------------------------------------------------------------------------
fr_lang = env['res.lang'].with_context(active_test=False).search([('code', '=', 'fr_FR')], limit=1)
if fr_lang and not fr_lang.active:
    fr_lang.action_activate_lang()

mad = env['res.currency'].with_context(active_test=False).search([('name', '=', 'MAD')], limit=1)
eur = env['res.currency'].with_context(active_test=False).search([('name', '=', 'EUR')], limit=1)
if mad and not mad.active:
    mad.active = True
if eur and not eur.active:
    eur.active = True

maroc = env.ref('base.ma')
company = env.company
company_vals = {
    'name': 'Coopérative TIGMI ARGANE',
    'country_id': maroc.id,
    'city': 'Essaouira',
    'street': "Route d'Agadir, Km 12 — Tidzi",
    'zip': '44000',
    'email': 'contact@tigmi-argane.ma',
    'phone': '+212 524 47 00 00',
}
if mad and company.currency_id != mad:
    company_vals['currency_id'] = mad.id
company.write(company_vals)
company.partner_id.write({
    'name': 'Coopérative TIGMI ARGANE',
    'country_id': maroc.id,
    'city': 'Essaouira',
    'lang': 'fr_FR',
})

if fr_lang:
    env['res.users'].search([('share', '=', False)]).write({'lang': 'fr_FR'})

# ---------------------------------------------------------------------------
# 2. Options Inventaire (Lots, Dates d'expiration, Emplacements) & Ventes (Listes de prix)
# ---------------------------------------------------------------------------
settings = env['res.config.settings'].create({
    'group_stock_production_lot': True,
    'group_lot_on_delivery_slip': True,
    'module_product_expiry': True,
    'group_expiry_date_on_delivery_slip': True,
    'group_stock_multi_locations': True,
    'group_product_pricelist': True,
})
settings.execute()

# ---------------------------------------------------------------------------
# 3. Emplacements Inventaire : Collecte & Boutique
# ---------------------------------------------------------------------------
warehouse = env['stock.warehouse'].search([('company_id', '=', company.id)], limit=1)
parent_loc = warehouse.view_location_id if warehouse else env.ref('stock.stock_location_stock').location_id
Location = env['stock.location']
for loc_name in ('Collecte', 'Boutique'):
    if not Location.search([('name', '=', loc_name), ('location_id', '=', parent_loc.id), ('usage', '=', 'internal')], limit=1):
        Location.create({
            'name': loc_name,
            'location_id': parent_loc.id,
            'usage': 'internal',
            'company_id': company.id,
        })

# ---------------------------------------------------------------------------
# 4. Produits du secteur Argan & Nomenclatures (mrp)
# ---------------------------------------------------------------------------
Product = env['product.product']
uom_kg = env.ref('uom.product_uom_kgm')
uom_unit = env.ref('uom.product_uom_unit')
uom_litre = env.ref('uom.product_uom_litre')

def get_or_create_product(name, vals):
    prod = Product.search([('name', '=', name)], limit=1)
    if prod:
        return prod
    data = {'name': name, 'type': 'consu', 'is_storable': True}
    data.update(vals)
    return Product.create(data)

# Matières premières & semi-finis
p_noix = get_or_create_product("Noix d'argan concassées (Qualité Bio)", {
    'uom_id': uom_kg.id,
    'tracking': 'lot', 'use_expiration_date': True, 'expiration_time': 180,
    'standard_price': 48.0, 'sale_ok': False, 'purchase_ok': False,
})
p_amandes = get_or_create_product("Amandes grillées du Souss", {
    'uom_id': uom_kg.id,
    'tracking': 'lot', 'standard_price': 85.0, 'sale_ok': False, 'purchase_ok': True,
})
p_miel = get_or_create_product("Miel de thym de l'Atlas", {
    'uom_id': uom_kg.id,
    'tracking': 'lot', 'standard_price': 140.0, 'sale_ok': False, 'purchase_ok': True,
})
p_huile_vrac = get_or_create_product("Huile d'argan bio en vrac", {
    'uom_id': uom_litre.id,
    'tracking': 'lot', 'use_expiration_date': True, 'expiration_time': 365,
    'standard_price': 310.0, 'sale_ok': False, 'purchase_ok': False,
})

# Emballages achetés
p_flacon_vide_100 = get_or_create_product("Flacon verre ambré 100 ml (vide)", {
    'uom_id': uom_unit.id,
    'tracking': 'none', 'standard_price': 8.5, 'sale_ok': False, 'purchase_ok': True,
})
p_flacon_vide_250 = get_or_create_product("Flacon verre ambré 250 ml (vide)", {
    'uom_id': uom_unit.id,
    'tracking': 'none', 'standard_price': 12.0, 'sale_ok': False, 'purchase_ok': True,
})
p_pot_200 = get_or_create_product("Pot en verre 200 g (vide)", {
    'uom_id': uom_unit.id,
    'tracking': 'none', 'standard_price': 7.5, 'sale_ok': False, 'purchase_ok': True,
})
p_etiquette = get_or_create_product("Étiquette Tigmi Argane Bio", {
    'uom_id': uom_unit.id,
    'tracking': 'none', 'standard_price': 1.2, 'sale_ok': False, 'purchase_ok': True,
})
p_carton = get_or_create_product("Carton d'expédition export (12 unités)", {
    'uom_id': uom_unit.id,
    'tracking': 'none', 'standard_price': 9.0, 'sale_ok': False, 'purchase_ok': True,
})

# Produits finis vendus (les 3 produits phares du cahier des charges)
p_huile_100 = get_or_create_product("Huile d'argan cosmétique bio 100 ml", {
    'uom_id': uom_unit.id,
    'tracking': 'lot', 'use_expiration_date': True, 'expiration_time': 730,
    'list_price': 190.0, 'standard_price': 42.0, 'sale_ok': True, 'purchase_ok': False,
})
p_huile_250 = get_or_create_product("Huile d'argan alimentaire bio 250 ml", {
    'uom_id': uom_unit.id,
    'tracking': 'lot', 'use_expiration_date': True, 'expiration_time': 540,
    'list_price': 260.0, 'standard_price': 92.0, 'sale_ok': True, 'purchase_ok': False,
})
p_amlou = get_or_create_product("Amlou traditionnel bio (Pot 200 g)", {
    'uom_id': uom_unit.id,
    'tracking': 'lot', 'use_expiration_date': True, 'expiration_time': 365,
    'list_price': 130.0, 'standard_price': 48.0, 'sale_ok': True, 'purchase_ok': False,
})

# Nomenclatures (noix -> huile vrac -> flacons 100 ml / 250 ml + amlou)
Bom = env['mrp.bom']
def ensure_bom(code, product_tmpl, product_qty, product_uom, lines):
    if Bom.search([('code', '=', code)], limit=1):
        return
    Bom.create({
        'code': code,
        'product_tmpl_id': product_tmpl.id,
        'product_qty': product_qty,
        'product_uom_id': product_uom.id,
        'type': 'normal',
        'bom_line_ids': [
            (0, 0, {'product_id': p.id, 'product_qty': qty, 'product_uom_id': uom.id})
            for p, qty, uom in lines
        ],
    })

ensure_bom('BOM-PRESSAGE-VRAC', p_huile_vrac.product_tmpl_id, 10.0, uom_litre, [
    (p_noix, 30.0, uom_kg),
])
ensure_bom('BOM-FLACON-250ML', p_huile_250.product_tmpl_id, 1.0, uom_unit, [
    (p_huile_vrac, 0.25, uom_litre),
    (p_flacon_vide_250, 1.0, uom_unit),
    (p_etiquette, 1.0, uom_unit),
])
ensure_bom('BOM-FLACON-100ML', p_huile_100.product_tmpl_id, 1.0, uom_unit, [
    (p_huile_vrac, 0.10, uom_litre),
    (p_flacon_vide_100, 1.0, uom_unit),
    (p_etiquette, 1.0, uom_unit),
])
ensure_bom('BOM-AMLOU-200G', p_amlou.product_tmpl_id, 1.0, uom_unit, [
    (p_amandes, 0.12, uom_kg),
    (p_huile_vrac, 0.05, uom_litre),
    (p_miel, 0.03, uom_kg),
    (p_pot_200, 1.0, uom_unit),
    (p_etiquette, 1.0, uom_unit),
])

# ---------------------------------------------------------------------------
# 5. Achats : 3 fournisseurs marocains + règles min/max sur flacons
# ---------------------------------------------------------------------------
Partner = env['res.partner']
SupplierInfo = env['product.supplierinfo']

def get_or_create_partner(name, vals):
    p = Partner.search([('name', '=', name)], limit=1)
    if p:
        return p
    return Partner.create({'name': name, **vals})

v_flacons = get_or_create_partner('Verrerie Souss Emballages', {
    'is_company': True, 'supplier_rank': 1, 'city': 'Agadir',
    'country_id': maroc.id, 'email': 'contact@verrerie-souss.ma', 'phone': '+212 528 84 11 22',
})
v_etiquettes = get_or_create_partner('Imprimerie Mogador', {
    'is_company': True, 'supplier_rank': 1, 'city': 'Essaouira',
    'country_id': maroc.id, 'email': 'devis@imprimerie-mogador.ma', 'phone': '+212 524 78 33 44',
})
v_cartons = get_or_create_partner('Cartonnerie Atlas', {
    'is_company': True, 'supplier_rank': 1, 'city': 'Marrakech',
    'country_id': maroc.id, 'email': 'ventes@cartonnerie-atlas.ma', 'phone': '+212 524 33 55 66',
})

for prod, vendor, price in [
    (p_flacon_vide_100, v_flacons, 8.5),
    (p_flacon_vide_250, v_flacons, 12.0),
    (p_pot_200, v_flacons, 7.5),
    (p_etiquette, v_etiquettes, 1.2),
    (p_carton, v_cartons, 9.0),
]:
    if not SupplierInfo.search([('partner_id', '=', vendor.id), ('product_tmpl_id', '=', prod.product_tmpl_id.id)], limit=1):
        SupplierInfo.create({
            'partner_id': vendor.id,
            'product_tmpl_id': prod.product_tmpl_id.id,
            'currency_id': mad.id if mad else company.currency_id.id,
            'price': price,
            'min_qty': 100.0,
            'delay': 5,
        })

Orderpoint = env['stock.warehouse.orderpoint']
stock_loc = warehouse.lot_stock_id if warehouse else env.ref('stock.stock_location_stock')
pack_50 = env['uom.uom'].search([
    ('relative_uom_id', '=', uom_unit.id), ('relative_factor', '=', 50.0),
], limit=1)
if not pack_50:
    pack_50 = env['uom.uom'].create({
        'name': 'Lot de 50 unités', 'relative_uom_id': uom_unit.id, 'relative_factor': 50.0,
    })
for prod, min_q, max_q in [
    (p_flacon_vide_100, 100.0, 500.0),
    (p_flacon_vide_250, 100.0, 500.0),
]:
    prod.product_tmpl_id.write({'uom_ids': [(4, pack_50.id)]})
    if not Orderpoint.search([('product_id', '=', prod.id), ('location_id', '=', stock_loc.id)], limit=1):
        Orderpoint.create({
            'product_id': prod.id,
            'location_id': stock_loc.id,
            'product_min_qty': min_q,
            'product_max_qty': max_q,
            'replenishment_uom_id': pack_50.id,
        })

# ---------------------------------------------------------------------------
# 6. Ventes : Listes de prix MAD & EUR, conditions de paiement & Clients
# ---------------------------------------------------------------------------
Pricelist = env['product.pricelist']
pl_mad = Pricelist.search([('name', '=', 'Tarif Boutique (MAD)')], limit=1)
if not pl_mad and mad:
    pl_mad = Pricelist.create({
        'name': 'Tarif Boutique (MAD)',
        'currency_id': mad.id,
        'item_ids': [
            (0, 0, {'applied_on': '1_product', 'product_tmpl_id': p_huile_100.product_tmpl_id.id, 'compute_price': 'fixed', 'fixed_price': 190.0}),
            (0, 0, {'applied_on': '1_product', 'product_tmpl_id': p_huile_250.product_tmpl_id.id, 'compute_price': 'fixed', 'fixed_price': 260.0}),
            (0, 0, {'applied_on': '1_product', 'product_tmpl_id': p_amlou.product_tmpl_id.id, 'compute_price': 'fixed', 'fixed_price': 130.0}),
        ],
    })

pl_eur = Pricelist.search([('name', '=', 'Tarif Export (EUR)')], limit=1)
if not pl_eur and eur:
    pl_eur = Pricelist.create({
        'name': 'Tarif Export (EUR)',
        'currency_id': eur.id,
        'item_ids': [
            (0, 0, {'applied_on': '1_product', 'product_tmpl_id': p_huile_100.product_tmpl_id.id, 'compute_price': 'fixed', 'fixed_price': 18.0}),
            (0, 0, {'applied_on': '1_product', 'product_tmpl_id': p_huile_250.product_tmpl_id.id, 'compute_price': 'fixed', 'fixed_price': 25.0}),
            (0, 0, {'applied_on': '1_product', 'product_tmpl_id': p_amlou.product_tmpl_id.id, 'compute_price': 'fixed', 'fixed_price': 12.5}),
        ],
    })

PaymentTerm = env['account.payment.term']
pt_export = PaymentTerm.search([('name', '=', 'Export 30 jours net')], limit=1)
if not pt_export:
    pt_export = PaymentTerm.create({
        'name': 'Export 30 jours net',
        'line_ids': [(0, 0, {'value': 'percent', 'value_amount': 100.0, 'nb_days': 30})],
    })

# Clients réalistes (2 importateurs européens + boutique locale)
get_or_create_partner('BioNatur GmbH (Importateur Berlin)', {
    'is_company': True, 'customer_rank': 1, 'city': 'Berlin',
    'country_id': env.ref('base.de').id, 'email': 'import@bionatur.de',
    'property_product_pricelist': pl_eur.id if pl_eur else False,
    'property_payment_term_id': pt_export.id,
})
get_or_create_partner('Maison Orientale SAS (Importateur Lyon)', {
    'is_company': True, 'customer_rank': 1, 'city': 'Lyon',
    'country_id': env.ref('base.fr').id, 'email': 'achats@maison-orientale.fr',
    'property_product_pricelist': pl_eur.id if pl_eur else False,
    'property_payment_term_id': pt_export.id,
})
get_or_create_partner('Boutique Médina Essaouira', {
    'is_company': True, 'customer_rank': 1, 'city': 'Essaouira',
    'country_id': maroc.id, 'email': 'boutique@tigmi-argane.ma',
    'property_product_pricelist': pl_mad.id if pl_mad else False,
})

# ---------------------------------------------------------------------------
# 7. Collecte & Qualité (Données réalistes coop_adherente + coop_export_lot)
# ---------------------------------------------------------------------------
Adherente = env['coop.adherente']
Livraison = env['coop.livraison']

adh_specs = [
    ('Fatima AIT BRAHIM', 'EE451201', 'Tidzi', '0661-112233', date(2024, 3, 15), True),
    ('Khadija OUHMANE', 'EE489312', 'Smimou', '0662-223344', date(2024, 4, 2), True),
    ('Amina IDRISSI', 'EE512098', 'Tamanar', '0663-334455', date(2024, 5, 10), True),
    ('Zahra BENALI', 'EE534901', 'Ida Ougourd', '0664-445566', date(2025, 1, 20), True),
    ('Mina EL MANSOURI', 'EE590112', 'Sidi Kaouki', '0665-556677', date(2026, 2, 1), False),
]
adherentes = []
for name, cin, douar, phone, d_adh, cot in adh_specs:
    a = Adherente.search([('cin', '=', cin)], limit=1)
    if not a:
        a = Adherente.create({
            'name': name, 'cin': cin, 'douar': douar,
            'phone': phone, 'date_adhesion': d_adh, 'cotisation_payee': cot,
        })
    adherentes.append(a)

if not Livraison.search([], limit=1):
    l1 = Livraison.create({'adherente_id': adherentes[0].id, 'date': date(2026, 10, 12), 'qualite': 'A', 'poids': 85.5, 'state': 'paid', 'date_paiement': date(2026, 10, 31)})
    l2 = Livraison.create({'adherente_id': adherentes[1].id, 'date': date(2026, 10, 18), 'qualite': 'B', 'poids': 110.0, 'state': 'paid', 'date_paiement': date(2026, 10, 31)})
    l3 = Livraison.create({'adherente_id': adherentes[0].id, 'date': date(2026, 11, 5), 'qualite': 'A', 'poids': 120.0, 'state': 'validated'})
    l4 = Livraison.create({'adherente_id': adherentes[2].id, 'date': date(2026, 11, 14), 'qualite': 'A', 'poids': 95.0, 'state': 'validated'})
    Livraison.create({'adherente_id': adherentes[3].id, 'date': date(2026, 12, 3), 'qualite': 'C', 'poids': 64.0, 'state': 'draft'})
    Livraison.create({'adherente_id': adherentes[1].id, 'date': date(2026, 12, 10), 'qualite': 'A', 'poids': 102.5, 'state': 'validated'})

    # Lots export + analyses laboratoire
    Lot = env['stock.lot']
    Analyse = env['coop.analyse']
    lot1 = Lot.create({
        'name': 'LOT-TIGMI-2026-001',
        'product_id': p_huile_250.id,
        'company_id': company.id,
        'pays_destination_id': env.ref('base.de').id,
        'certificat_bio_num': 'MA-BIO-2026-0142',
        'certificat_bio_date': date(2026, 10, 20),
        'livraison_origine_ids': [(6, 0, [l1.id, l2.id])],
    })
    Analyse.create({
        'lot_id': lot1.id,
        'laboratoire': "LOARC Casablanca",
        'date': date(2026, 10, 25),
        'acidite': 0.45,
        'indice_peroxyde': 6.2,
        'state': 'done',
        'remarques': 'Lot conforme aux normes export UE.',
    })
    lot1.action_mark_ready()

    lot2 = Lot.create({
        'name': 'LOT-TIGMI-2026-002',
        'product_id': p_huile_100.id,
        'company_id': company.id,
        'pays_destination_id': env.ref('base.fr').id,
        'certificat_bio_num': 'MA-BIO-2026-0155',
        'certificat_bio_date': date(2026, 11, 10),
        'livraison_origine_ids': [(6, 0, [l3.id, l4.id])],
    })
    Analyse.create({
        'lot_id': lot2.id,
        'laboratoire': 'Laboratoire Agréé Agadir',
        'date': date(2026, 11, 18),
        'acidite': 1.15,
        'indice_peroxyde': 14.8,
        'state': 'done',
        'remarques': "Acidité > 0,8 % : lot bloqué à l'export.",
    })

# ---------------------------------------------------------------------------
# 8. Les 5 acteurs (Utilisateurs + liaison portail adhérente)
# ---------------------------------------------------------------------------
def ref(xmlid):
    return env.ref(xmlid).id

Users = env['res.users'].with_context(no_reset_password=True)
actors = [
    {
        'name': 'Khadija EL FASSI (Présidente)',
        'login': 'presidente@tigmi-argane.ma',
        'groups': [
            'base.group_user', 'base.group_erp_manager', 'base.group_system',
            'coop_adherente.group_coop_collecte_manager',
            'coop_export_lot.group_coop_qualite_manager',
            'mrp.group_mrp_manager', 'stock.group_stock_manager',
            'sales_team.group_sale_manager', 'account.group_account_manager',
        ],
    },
    {
        'name': 'Nadia BENJELLOUN (Responsable collecte)',
        'login': 'collecte@tigmi-argane.ma',
        'groups': ['base.group_user', 'coop_adherente.group_coop_collecte_user'],
    },
    {
        'name': 'Salma TAZI (Responsable production)',
        'login': 'production@tigmi-argane.ma',
        'groups': ['base.group_user', 'mrp.group_mrp_manager', 'stock.group_stock_manager'],
    },
    {
        'name': 'Houda BERRADA (Commerciale export)',
        'login': 'export@tigmi-argane.ma',
        'groups': ['base.group_user', 'sales_team.group_sale_manager', 'account.group_account_invoice'],
    },
    {
        'name': 'Fatima AIT BRAHIM (Adhérente)',
        'login': 'adherente@tigmi-argane.ma',
        'groups': ['base.group_portal'],
        'link_adh': adherentes[0],
    },
]

for actor in actors:
    vals = {
        'name': actor['name'],
        'login': actor['login'],
        'email': actor['login'],
        'password': 'tigmi2026',
        'group_ids': [(6, 0, [ref(g) for g in actor['groups']])],
        'active': True,
    }
    if fr_lang:
        vals['lang'] = 'fr_FR'
    user = Users.search([('login', '=', actor['login'])], limit=1)
    if user:
        user.write(vals)
    else:
        user = Users.create(vals)
    if actor.get('link_adh'):
        actor['link_adh'].write({'user_id': user.id})

env['ir.config_parameter'].sudo().set_param('coop_tigmi.seed_complete', '1')
env.cr.commit()
print('INIT_TIGMI_CLEAN_OK')
