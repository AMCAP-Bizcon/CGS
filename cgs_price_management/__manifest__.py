{
    'name': 'CGS Price Management',
    'depends': [
        'base',
        'sale_management',
        'cgs',
        'product',
        'purchase',
    ],
    'application': True,
    'data': [
        'security/ir.model.access.csv',
        'views/product_pricelist_views.xml',
        'views/product_pricelist_item_views.xml',
        'views/cgs_vendor_pricelists_views.xml',
        'wizard/product_pricelist_item_update_wizard.xml',
        'wizard/cgs_vendor_price_list_bulk_update_price_views.xml'
    ]
}
