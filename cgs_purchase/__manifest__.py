{
    'name': 'CGS Purchase',
    'depends': [
        'base',
        'sale_management',
        'cgs_entity',
        'cgs_fulfillment'
    ],
    'application': True,
    'data': [
        'data/products.xml',
        'security/ir.model.access.csv',
        'wizard/cgs_vendor_invoice_wizard.xml',
        'wizard/cgs_vendor_pricelist_wizard.xml',
        'views/account_move_views.xml',
        'views/cgs_vendor_views.xml',
        'views/cgs_account_views.xml',
        'views/cgs_vendor_menu.xml',
        'views/product_supplier_info_views.xml'
    ]
}
