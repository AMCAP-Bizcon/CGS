import logging

from odoo import models, fields

_logger = logging.getLogger(__name__)


class CgsFulfillmentBase(models.AbstractModel):
    _inherit = 'cgs.fulfillment.base'

    _name = 'cgs.fulfillment.base'
    _description = 'Fulfillment Base'

    is_gems_enabled = fields.Boolean(related='entity_id.is_gems_enabled')

    show_governance_report = fields.Boolean(related='entity_id.show_governance_report')

    def action_gems_governance_report(self):
        self.ensure_one()
        return self.entity_id.action_gems_governance_report()
