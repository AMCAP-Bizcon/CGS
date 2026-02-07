from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    set_default_values_to_new_columns(env)
    update_billing_method_values(env)


def set_default_values_to_new_columns(env):
    env.cr.execute(
        f"""
        UPDATE res_company
        SET ar_filing_billing_method_id = %s, 
            sop_billing_method_id = %s,
            billing_in_arrears_frequency_id = %s;
    """,
        (
            env.ref("cgs.billing_method_manual_invoice").id,
            env.ref("cgs.billing_method_manual_invoice").id,
            env.ref("cgs.billing_in_arrears_frequency_monthly").id,
        ),
    )
    env.cr.execute(
        f"""
        UPDATE res_partner
        SET ar_filing_billing_method_id = %s, 
            sop_billing_method_id = %s,
            billing_in_arrears_frequency_id = %s
        WHERE cgs_type = 'account';
    """,
        (
            env.ref("cgs.generic_inherit").id,
            env.ref("cgs.generic_inherit").id,
            env.ref("cgs.generic_inherit").id,
        ),
    )


def update_billing_method_values(env):
    mapping = {
        "property_billing_method_id": [
            (
                env.ref("cgs.billing_method_cc").id,
                env.ref("cgs.billing_method_CC").id,
            ),
            (
                env.ref("cgs.billing_method_pre_pay").id,
                env.ref("cgs.billing_method_invoice").id,
            ),
        ],
        "transactional_billing_method_id": [
            (
                env.ref("cgs.billing_method_cc").id,
                env.ref("cgs.transact_pre_pay_cc").id,
            ),
            (
                env.ref("cgs.billing_method_pre_pay").id,
                env.ref("cgs.transact_pre_pay_invoice").id,
            ),
            (
                env.ref("cgs.billing_method_manual_invoice").id,
                env.ref("cgs.transact_manual_invoice").id,
            ),
            (
                env.ref("cgs.billing_method_in_arrears").id,
                env.ref("cgs.transact_billing_in_arrears").id,
            ),
        ],
        "renewal_billing_method_id": [
            (
                env.ref("cgs.billing_method_cc").id,
                env.ref("cgs.renewal_pre_pay_cc").id,
            ),
            (
                env.ref("cgs.billing_method_pre_pay").id,
                env.ref("cgs.renewal_pre_pay_invoice").id,
            ),
            (
                env.ref("cgs.billing_method_auto_invoice").id,
                env.ref("cgs.renewal_auto_invoice").id,
            ),
            (
                env.ref("cgs.billing_method_manual_invoice").id,
                env.ref("cgs.renewal_manual_invoice").id,
            ),
        ],
    }

    tables = ["res_company", "res_partner"]
    for field, values in mapping.items():
        for new_value, old_value in values:
            for table in tables:
                env.cr.execute(
                    f"""
                        UPDATE {table}
                        SET {field} = %s
                        WHERE {field} = %s;
                    """,
                    (new_value, old_value),
                )
    old_ids = [
        old_id for field_values in mapping.values() for new_id, old_id in field_values
    ]
    env.cr.execute(
        """
        DELETE
        FROM subscription_renewal_setting
        WHERE id IN %s;
        DELETE
        FROM ir_model_data
        WHERE res_id IN %s
          AND model = 'subscription.renewal.setting';
        """,
        (tuple(old_ids), tuple(old_ids)),
    )
