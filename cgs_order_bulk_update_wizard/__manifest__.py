{
    'name': "CGS Order Bulk Update Wizard",
    # any module necessary for this one to work correctly
    'depends': [
        'base',
        'sale_management',
        'cgs_fulfillment'
    ],
    'application': True,
    # always loaded
    'data': [
        'security/ir.model.access.csv',
        'wizard/cgs_order_bulk_update_wizard.xml',
        'wizard/cgs_order_bulk_update_wizard_order_line_views.xml',
        'wizard/cgs_order_bulk_update_wizard_search_term_views.xml',
        'wizard/cgs_order_bulk_update_wizard_timeframe_views.xml'
    ],
    'license': 'Other proprietary'
}
