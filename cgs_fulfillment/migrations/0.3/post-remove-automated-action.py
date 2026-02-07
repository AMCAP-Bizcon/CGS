from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    # We need this migration because the automated action was created as noupdate=True,
    # so removing the xml record make no changes on the db.
    env = api.Environment(cr, SUPERUSER_ID, {})
    action = env.ref("cgs_fulfillment.cgs_WCL_submit_action", raise_if_not_found=False)
    if action:
        action.unlink()

