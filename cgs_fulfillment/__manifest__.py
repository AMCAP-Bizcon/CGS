# -*- coding: utf-8 -*-
{
    'name': "CGS Fulfillment",

    'summary': """
        Short (1 phrase/line) summary of the module's purpose, used as
        subtitle on modules listing or apps.openerp.com""",

    'description': """
        Long description of module's purpose
    """,

    'author': "My Company",
    'website': "http://www.yourcompany.com",
    'images': [],
    'category': 'CGS',
    'version': '15.0.0.9.2',
    # any module necessary for this one to work correctly
    'depends': [
        'base',
        'sale_management',
        'cgs_account',
        'cgs_entity',
        'cgs_order_wizard',
        "base_automation",
    ],
    'application': True,
    'assets': {
        'web.assets_backend': [
            'cgs_fulfillment/static/src/js/badge_with_tooltip.js',
            'cgs_fulfillment/static/src/js/relational_fields.js',
            'cgs_fulfillment/static/src/js/list_controller.js',
            'cgs_fulfillment/static/src/js/form_controller.js',
            'cgs_fulfillment/static/src/js/scroll_to_notes.js',
            'cgs_fulfillment/static/scss/style.scss',
            'cgs_fulfillment/static/scss/email_template_base.scss',
        ]
    },
    # always loaded
    'data': [
        'security/cgs_fulfillment_security.xml',
        'security/ir.model.access.csv',
        'views/dba_rules_views.xml',
        'views/cgs_entity_evidence_views.xml',
        'views/cgs_fulfillment_boat_views.xml',
        'views/cgs_fulfillment_dba_views.xml',
        'views/cgs_fulfillment_disbursement_views.xml',
        'views/cgs_fulfillment_unit_views.xml',
        'views/cgs_fulfillment_views.xml',
        'views/cgs_fulfillment_menus.xml',
        'views/product_template_views.xml',
        'views/sale_order_views.xml',
        'views/cgs_account_views.xml',
        'views/account_move_views.xml',
        'wizard/cgs_fulfillment_assignment_views.xml',
        'wizard/cgs_fulfillment_no_evidence_views.xml',
        'wizard/cgs_fulfillment_status_views.xml',
        'wizard/cgs_fulfillment_bulk_resubmit.xml',
        'wizard/cgs_fulfillment_email_evidence_views.xml',
        'wizard/cgs_fulfillment_email_evidence_template.xml',
        'wizard/cgs_fulfillment_action_required_views.xml',
        'data/mail_template_data.xml',
        'views/mail_template_views.xml',
        'data/mail_template_exception_cs.xml',
        'data/exception_reason_data.xml',
        'data/ir_cron_data.xml',
        'data/cgs_fulfillment_config_params.xml',
        'data/cgs.fulfillment.payee.csv',
        'data/webhook_option_data.xml',
        'wizard/cgs_fulfillment_custom_webhook.xml',
        'views/cgs_fulfillment_ucc_views.xml',
        'wizard/cgs_fulfillment_update_ucc_search_results_views.xml',
        'views/cgs_fulfillment_ucc_views.xml',
        'report/cgs_fulfillment_ucc_fulfillment_report.xml',
        'report/cgs_filer_workload.xml',
        'wizard/cgs_fulfillment_update_ucc_search_results_views.xml',
        'wizard/cgs_fulfillment_email_vendor.xml',
        'wizard/cgs_fulfillment_vendor_assignment_views.xml',
        'wizard/cgs_fulfillment_email_vendor_kit.xml',
        'views/ra_address_views.xml',
        'data/automated_action_data.xml',
        'views/cgs_entity_views.xml',
        'report/sale_report_views.xml',
        'data/action_required_reason_data.xml',
        'views/cgs_background_jobs.xml',
        'views/cgs_state_link_views.xml',
    ],
    'license': 'Other proprietary'
}
