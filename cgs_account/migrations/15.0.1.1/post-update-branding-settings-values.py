from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    set_default_values_to_new_columns(env)

def set_default_values_to_new_columns(env):
    env.cr.execute(
        f"""
        UPDATE res_company
        SET default_from_name_id = %s, 
            default_from_email_id = %s,
            brand_signature_line_id = %s,
            co_branded_id = %s,
            web_help_url_id = %s;
    """, (
            env.ref("cgs.branding_from_name_corporate_creations").id,
            env.ref("cgs.branding_from_email_contactus").id,
            env.ref("cgs.branding_signature_corporate_creations").id,
            env.ref("cgs.branding_not_co_branded").id,
            env.ref("cgs.branding_url_corporate_creations").id
        )
    )
    inherit_option_id = env.ref("cgs.branding_inherit").id
    env.cr.execute(
        f"""
        UPDATE res_partner
        SET default_from_name_id = %s, 
            default_from_email_id = %s,
            brand_signature_line_id = %s,
            co_branded_id = %s,
            web_help_url_id = %s,
            header_color_inherited = %s,
            cta_button_color_inherited = %s
        WHERE cgs_type = 'account';
    """,(
            inherit_option_id,
            inherit_option_id,
            inherit_option_id,
            inherit_option_id,
            inherit_option_id,
            True,
            True
        )
    )