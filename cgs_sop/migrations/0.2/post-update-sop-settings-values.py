from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    set_default_values_to_new_columns(env)

def set_default_values_to_new_columns(env):
    env.cr.execute(
        f"""
        UPDATE res_company
        SET sop_cover_sheet_required_id = %s, 
            sop_from_name_id = %s,
            sop_from_email_id = %s,
            gov_from_name_id = %s,
            gov_from_email_id = %s;
    """, (
            env.ref("cgs.cover_sheet_yes").id,
            env.ref("cgs.sop_from_name_team").id,
            env.ref("cgs.sop_from_email_team").id,
            env.ref("cgs.gov_from_name_team").id,
            env.ref("cgs.gov_from_email_team").id
        )
    )
    inherit_option_id = env.ref("cgs.sop_gov_inherit").id
    env.cr.execute(
        f"""
        UPDATE res_partner
        SET sop_cover_sheet_required_id = %s, 
            sop_from_name_id = %s,
            sop_from_email_id = %s,
            gov_from_name_id = %s,
            gov_from_email_id = %s
        WHERE cgs_type = 'account';
    """,(
            inherit_option_id,
            inherit_option_id,
            inherit_option_id,
            inherit_option_id,
            inherit_option_id
        )
    )
