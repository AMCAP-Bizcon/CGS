{
    'name': 'CGS Project',
    'version': '1.3',
    'depends': [
        'cgs',
        'cgs_order_wizard',
        'cgs_fulfillment'
    ],
    'data': [
        'data/cgs_project_data.xml',
        'data/ir_sequence_data.xml',
        'data/config_parameter.xml',
        'security/ir.model.access.csv',
        'security/cgs_project_security.xml',
        'views/cgs_project_view.xml',
        'views/sale_order_view.xml',
        'views/cgs_fulfillment_workflow_view.xml',
        'views/cgs_fulfillment_boat_view.xml',
        'views/cgs_fulfillment_dba_view.xml',
        'views/cgs_fulfillment_ucc_view.xml',
        'views/cgs_fulfillment_unit_view.xml',
        'views/sale_order_views.xml',
        'wizard/cgs_order_wizard_entity_views.xml',
        'wizard/cgs_order_assign_project_views.xml',
        'report/sale_report_views.xml',

        # other data files if any
    ],
    'application': True
}
