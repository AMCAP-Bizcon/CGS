{
    'name': 'CGS Account',
    'depends': [
        'base',
        'sale',
        'cgs'
    ],
    'application': True,
    'version': '15.0.1.2',
    'assets': {
        'web.assets_backend': [
            'cgs_account/static/src/js/basic_view.js',
            'cgs_account/static/src/js/disable_inline_editing.js',
            'cgs_account/static/src/css/custom.css',
        ]
    },
    'data': [
        'data/res_partner_sequence.xml',
        'security/cgs_account_security.xml',
        'security/ir.model.access.csv',
        'views/cgs_account_views.xml',
        'views/cgs_account_contact_views.xml',
        'views/cgs_account_menus.xml',
        'views/res_partner_views.xml',
        'views/account_invoice_send_views.xml',
        'views/cgs_vendor_views.xml',
        'wizard/cgs_account_manager_assignment_views.xml',
        'views/revenue_breakdown_report.xml',
        'views/account_move_template.xml',
        'views/cgs_customer_invoice_portal_views.xml',
    ]
}
