{
    'name': 'Health Check',
    'depends': [
        'base',
        #   #NOT CODE DEPENDENCIES#
        #
        # They are declared here to ensure the addons are installed as part of
        # the deployment process.
        #
        # They can be removed after the release where they were added,
        # as the addon will already be installed in the production database.
        'cgs_log_lock_date_changes',
        'cgs_order_bulk_update_wizard',
        'cgs_proforma_invoice',
        'cgs_audit',
        'cgs_prepayment',
        'cgs_custom_fields',
        'cgs_gems_integration',
        'cgs_le_stripe_moto_cards_manager',
    ],
    'application': True,
}
