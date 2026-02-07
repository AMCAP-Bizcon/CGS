{
    'name': "CGS Order Wizard",
    # any module necessary for this one to work correctly
    'depends': [
        'base',
        'sale_management',
        'cgs_account',
        'cgs_entity'
    ],
    'application': True,
    # always loaded
    'data': [
        'security/ir.model.access.csv',
        'wizard/cgs_order_wizard_views.xml',
        'wizard/cgs_order_wizard_document_views.xml',
        'wizard/cgs_order_wizard_entity_views.xml',
        'wizard/cgs_order_wizard_configuration_views.xml',
        'wizard/cgs_order_wizard_formation_views.xml',
        'wizard/cgs_order_wizard_service_views.xml',
        'wizard/cgs_order_wizard_qualification_views.xml',
        'wizard/cgs_order_wizard_boat_views.xml',
        'wizard/cgs_order_wizard_renewal_views.xml',
        'wizard/cgs_order_wizard_summary_views.xml',
        'wizard/sale_order_views.xml',
        'wizard/cgs_order_wizard_ucc_addon.xml',
        'wizard/cgs_order_wizard_dba_service.xml',
        'wizard/cgs_order_wizard_coa_views.xml',
        'wizard/cgs_order_wizard_ucc_selection_views.xml'
    ],
    'assets': {
        'web.assets_backend': [
            'cgs_order_wizard/static/src/js/**/*',
            'cgs_order_wizard/static/src/css/custom.css',
        ],
        'web.assets_qweb': [
            'cgs_order_wizard/static/src/xml/**/*',
        ],
    },
    'license': 'Other proprietary'
}
