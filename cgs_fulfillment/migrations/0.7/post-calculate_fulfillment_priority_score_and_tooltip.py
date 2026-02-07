from odoo import api, SUPERUSER_ID

def migrate(cr, version):
    self = api.Environment(cr, SUPERUSER_ID, {})['cgs.fulfillment.workflow']
    self._recompute_fulfillment_priority_scores()