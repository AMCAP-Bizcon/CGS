{
    'name': 'CGS Audit',
    'depends': [
        'queue_job',
        'cgs',
        'cgs_order_wizard',
        'cgs_entity',
        'cgs_account',
        'cgs_fulfillment',
        'cgs_project'
    ],
    'version': '1.5',
    'application': True,
    'assets': {
        'web.assets_backend': [
            'cgs_audit/static/src/js/autocomplete_entity.js',
            'cgs_audit/static/src/js/bulk_upload.js',
            'cgs_audit/static/src/downloads/audit_data_import_template_galaxy.xlsx',
            'cgs_audit/static/src/css/style.scss'
        ],
    },
    'data': [
        'security/cgs_audit_security.xml',
        'security/ir.model.access.csv',
        'wizard/cgs_order_wizard_audit_selection_views.xml',
        'wizard/cgs_order_wizard_configuration_views.xml',
        'wizard/cgs_audit_fulfillment_review_wizard_views.xml',
        'views/sale_order_views.xml',
        'views/cgs_fulfillment_audit_views.xml',
        'views/cgs_project_view.xml',
        'views/cgs_audit_menu.xml',
        'views/cgs_background_jobs.xml',
        'data/manager_next_steps_data.xml',
        'wizard/cgs_create_project_wizard_views.xml',
        'wizard/cgs_audit_fulfillment_bulk_review_wizard_views.xml',
        'wizard/cgs_audit_assignment_views.xml',
    ]
}
