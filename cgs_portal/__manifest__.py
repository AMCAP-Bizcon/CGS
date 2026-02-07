{
    'name': 'CGS Portal',
    'depends': [
        'base',
        'portal',
        'purchase',
        'cgs',
        'cgs_fulfillment',
    ],
    'application': True,
    'data': [
        'views/portal_templates.xml',
        'views/partner_sale_portal_templates.xml',
        'views/fulfillment_portal_templates.xml',
        'views/web_backend_updates.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'cgs_portal/static/src/js/portal_my_fulfillment.js',
            'cgs_portal/static/src/js/portal_partner_order.js',
            'cgs_portal/static/src/scss/style.scss',
        ],
        'web.assets_backend': [
            'cgs_portal/static/src/js/custom_title.js',
        ],
    }
}
