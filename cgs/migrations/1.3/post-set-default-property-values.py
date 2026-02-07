from odoo import api, SUPERUSER_ID
from odoo.addons.cgs.const import SUBSCRIPTION_INHERIT_PARENT_SETTING


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    generic_inherit = env.ref("cgs.generic_inherit").id
    cr.execute(
        """
    UPDATE res_partner SET 
        yearly_renewal_month = %s,
        sub_renewal_timing_id = %s,
        ar_filing_timing_id = %s,
        ar_pre_payment_required_id = %s,
        em_platform_id = %s,
        transactional_billing_method_id = %s,
        renewal_billing_method_id = %s,
        renewal_proforma_required_id = %s
    WHERE cgs_type = 'account'
    """,
        (
            SUBSCRIPTION_INHERIT_PARENT_SETTING[0],
            generic_inherit,
            generic_inherit,
            generic_inherit,
            generic_inherit,
            generic_inherit,
            generic_inherit,
            generic_inherit,
        ),
    )
    cr.execute(
        """
    UPDATE res_company SET 
        sub_renewal_timing_id = %s
    WHERE sub_renewal_timing_id IS NULL
    """,
        (env.ref("cgs.renewal_timing_yearly").id,),
    )
    cr.execute(
        """
    UPDATE res_company SET 
        ar_filing_timing_id = %s
    WHERE ar_filing_timing_id IS NULL
    """,
        (env.ref("cgs.ar_filing_timing_yearly").id,),
    )
    cr.execute(
        """
    UPDATE res_company SET 
        ar_pre_payment_required_id = %s
    WHERE ar_pre_payment_required_id IS NULL
    """,
        (env.ref("cgs.ar_prepayment_required_yes").id,),
    )
