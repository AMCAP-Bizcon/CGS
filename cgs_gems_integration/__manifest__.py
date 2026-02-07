{
    'name': 'CGS GEMS Integration',
    'depends': [
        'cgs_fulfillment',
        'base_setup',
        'sale_management',
        'cgs_audit',
    ],
    'version': '0.2',
    'application': True,
    'data': [
        'security/ir.model.access.csv',
        'security/cgs_security.xml',
        'views/cgs_account_views.xml',
        'views/cgs_entity_views.xml',
        'views/sale_order_views.xml',
        'views/res_config_settings_views.xml',
        'views/cgs_entity_export_gems_changes.xml',
        'views/cgs_entity_views.xml',
        'views/cgs_fulfillment_dba_views.xml',
        'views/cgs_fulfillment_ucc_views.xml',
        'views/cgs_fulfillment_unit_views.xml',
        'views/export_gems_menu.xml',
        'views/cgs_project_view.xml',
        'views/cgs_fulfillment_audit_views.xml',
        'data/ir_cron_data.xml',
        'data/ra_agent_name_data.xml',
        'wizard/cgs_gems_integration_order_resync_wizard.xml',
        'wizard/cgs_order_wizard_audit_selection_views.xml',
        'wizard/cgs_audit_fulfillment_review_wizard_views.xml',
        'data/cgs_gems_integration_config_params.xml'
    ]
}
