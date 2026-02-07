{
    'name': 'CGS Renewal',
    'version': '1.2',
    'depends': [
        'cgs_entity',
        'cgs_le_stripe_moto_payments',
        'cgs_fulfillment',
        'cgs_proforma_invoice',
        'cgs_partner_integration',
        'cgs_order_wizard',
        'cgs_project',
    ],
    'application': True,
    'data': [
        'data/ir_cron_data.xml',
        'data/new_renewal_workflow_ir_cron_data.xml',
        'data/cgs_renewal_config_params.xml',
        'data/mail_template_data.xml',
        'views/product_views.xml',
        'views/sale_views.xml',
        'views/account_move_views.xml',
        'views/sale_template.xml',
        'views/cgs_proforma_invoice_views.xml',
        'views/cgs_fulfillment_views.xml',
        'security/ir.model.access.csv',
        'wizard/cgs_proforma_invoice_send_wizard_views.xml',
    ]
}
