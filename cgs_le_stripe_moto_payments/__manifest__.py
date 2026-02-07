{
    'name': 'CGS Moto Ext',
    'summary': """
        This module is intended to provide CGS specific modifications to the Moto payment plugin""",
    'depends': [
        'cgs_fulfillment',
        'le_stripe_moto_payments',
    ],
    'application': True,
    'data': [
        'security/ir.model.access.csv',
        'views/sale_order_views.xml',
        'views/account_move_line_view.xml',
    ]
}
