import logging

from odoo import api, SUPERUSER_ID

_logger = logging.getLogger(__name__)

def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    inherited = env.ref("cgs.generic_inherit").id
    top_level = env.ref("cgs.billing_responsible_party_top_level").id
    # Update cgs_response_deadline_setting
    env.cr.execute("""
    UPDATE res_partner 
    SET billing_responsible_party_id=%s 
    WHERE billing_responsible_party_id=%s AND parent_id IS NULL""", (top_level, inherited))
