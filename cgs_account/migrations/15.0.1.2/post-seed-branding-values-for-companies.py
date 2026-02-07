from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    wwi = env["res.company"].browse(1).exists()
    if wwi:
        wwi.write({
            "default_from_name_id": env.ref("cgs.branding_from_name_computershare").id,
            "brand_signature_line_id": env.ref("cgs.branding_signature_computershare").id,
        })
    ccp = env["res.company"].browse(2).exists()
    if ccp:
        ccp.write({
            "default_from_email_id": env.ref("cgs.branding_from_email_partnerships").id,
        })
    sd = env["res.company"].browse(35).exists()
    if sd:
        sd.write({
            "default_from_name_id": env.ref("cgs.branding_from_name_computershare").id,
        })
