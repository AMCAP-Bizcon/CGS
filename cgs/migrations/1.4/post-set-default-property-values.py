from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    top_level = env.ref("cgs.billing_responsible_party_top_level").id
    cr.execute(
        """
    UPDATE res_partner SET 
        billing_responsible_party_id = %s
    WHERE cgs_type = 'account' AND parent_id IS NULL
    """,
        (top_level,),
    )
    generic_inherit = env.ref("cgs.generic_inherit").id
    cr.execute(
        """
    UPDATE res_partner SET 
        billing_responsible_party_id = %s
    WHERE cgs_type = 'account' AND parent_id IS NOT NULL
    """,
        (generic_inherit,),
    )