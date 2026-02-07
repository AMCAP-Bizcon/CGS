{
    'name': 'CGS Autograph Integration',
    'depends': [
        'cgs',
        'cgs_fulfillment',
        'base_setup',
        'sale_management',

    ],
    'application': True,
    'data': [
        'data/cgs_config_params.xml',
        'data/ir_cron_data.xml',
        'security/ir.model.access.csv',
        'views/res_config_settings_views.xml',
        'views/cgs_fulfillment_unit_views.xml',
        'views/cgs_fulfillment_ucc_views.xml',
        'views/cgs_fulfillment_views.xml'
    ]
}
