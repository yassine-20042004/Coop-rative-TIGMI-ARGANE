import base64

from odoo.tools import file_open


def post_init_hook(env):
    website = env['website'].search([], limit=1)
    french = env['res.lang'].with_context(active_test=False).search([('code', '=', 'fr_FR')], limit=1)
    if not french.active:
        french.active = True
    website.write({
        'name': 'TIGMI ARGANE',
        'language_ids': [(6, 0, [french.id])],
        'default_lang_id': french.id,
    })
    demo_payment = env['payment.provider'].search([
        ('code', '=', 'demo'), ('company_id', '=', website.company_id.id),
    ], limit=1)
    if demo_payment:
        demo_payment.state = 'test'
    for menu in website.menu_id.child_id:
        if menu.url == '/':
            label = 'Accueil'
        elif menu.url == '/shop':
            label = 'Boutique'
        elif menu.url in ('/event', '/#notre-cooperative'):
            label = 'Notre coopérative'
            menu.url = '/#notre-cooperative'
        elif menu.url == '/contactus':
            label = 'Contact'
        else:
            continue
        menu.with_context(lang='en_US').name = label
        menu.with_context(lang='fr_FR').name = label

    products = [
        ("Huile d'argan alimentaire bio 250 ml", 'food', 'Huile alimentaire', True, None),
        ("Huile d'argan cosmétique bio 100 ml", 'cosmetic', 'Soin naturel', True, None),
        ("Amlou traditionnel bio (Pot 200 g)", 'amlou', 'Spécialité du terroir', True, None),
        ("Amandes grillées du Souss", 'almonds', 'Épicerie', False, 85.0),
        ("Miel de thym de l'Atlas", 'honey', 'Épicerie', False, 95.0),
        ("Huile d'argan bio en vrac", 'bulk', 'Format professionnel', False, 420.0),
    ]
    Product = env['product.template'].with_context(lang='en_US')
    for name, art, category, featured, price in products:
        product = Product.search([('name', '=', name)], limit=1)
        if not product:
            continue
        with file_open('tigmi_website/static/src/img/%s.png' % art, 'rb') as image:
            values = {
                'image_1920': base64.b64encode(image.read()),
                'website_published': True,
                'x_tigmi_featured': featured,
                'x_tigmi_category': category,
            }
        if price is not None and product.list_price <= 1:
            values['list_price'] = price
        product.write(values)
