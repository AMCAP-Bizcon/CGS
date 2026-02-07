{
    'name': 'CGS Partner Integration',
    # any module necessary for this one to work correctly
    'depends': ['base', 'sale_management', 'cgs', 'cgs_order_wizard', 'cgs_account', 'cgs_entity', 'cgs_autograph_integration','cgs_fulfillment'],
    'application': True,
    # always loaded
    'data': [
        'data/ir_cron_data.xml',
        'views/sale_order_views.xml'
    ],
    'license': 'Other proprietary'
}
