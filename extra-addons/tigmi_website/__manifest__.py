{
    'name': 'TIGMI ARGANE — Boutique',
    'version': '19.0.1.0.0',
    'category': 'Website',
    'summary': 'Accueil et identité visuelle de la boutique TIGMI ARGANE',
    'license': 'LGPL-3',
    'author': 'TIGMI ARGANE',
    'depends': ['website_sale', 'payment_demo', 'coop_adherente'],
    'data': ['views/homepage.xml'],
    'assets': {
        'web.assets_frontend': ['tigmi_website/static/src/css/storefront.css'],
    },
    'post_init_hook': 'post_init_hook',
    'installable': True,
}
