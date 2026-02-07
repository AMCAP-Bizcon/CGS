{
    'name': 'CGS Custom Fields',
    'depends': [
        'cgs',
        'cgs_entity',
        'cgs_account',
        'cgs_fulfillment'
    ],
    'application': True,
    'version': '1.1',
    'assets': {
        'web.assets_backend': [
            'cgs_custom_fields/static/src/js/custom_field_wizard.js'
        ]
    },
    'data': [
        'data/cgs_custom_field_export_data.xml',
        'data/mail_template_data.xml',
        'data/ir_cron_data.xml',
        'security/ir.model.access.csv',
        'views/cgs_custom_field_templates.xml',
        'views/cgs_account_views.xml',
        'views/sale_order_views.xml',
        'views/cgs_entity_views.xml',
        'wizard/cgs_custom_fields_wizard.xml',
        'wizard/custom_field_value_wizard.xml',
        'views/cgs_mas_report.xml',
        'views/cgs_custom_fields_import.xml',
        'views/sale_order_line_views.xml',
        
    ]
}
