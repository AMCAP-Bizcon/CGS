import logging
from odoo import models, fields, registry
_logger = logging.getLogger(__name__)

class EntityUnit(models.Model):
    _inherit = 'cgs.entity.unit'

    def get_agent_name(self):
        if not self.ra_id:
            return ""

        agent_name = f'{self.ra_id.first_name or ""} {self.ra_id.last_name or ""}' if not self.ra_id.is_company else self.ra_id.name
        config = self.env['ir.config_parameter'].sudo()

        return config.get_param(agent_name, agent_name)

    def write(self, vals):
        res = super(EntityUnit, self).write(vals)
        if vals.get('next_filing_date'):
            gems_ar_product_tag = self.env.ref('cgs.gems_ar_sync')
            '''
            For first time when orders are migrated we should not trigger gems sync as gems already has this information. 
            This parameter should be removed to start gems sync for future updates.
            '''
            config = self.env['ir.config_parameter'].sudo()
            ignore_legacy_order = config.get_param('cgs.ignore_legacy_order_gems_sync', False)
            for record in self:
                subscriptions = record.entity_id._active_ar_subscriptions(jurisdiction=record.jurisdiction_id, gems_ar=True)

                order_line = record.entity_id.order_ids.order_line.filtered(
                    lambda line: line.order_id.state in ['sale', 'done']
                                 and line.product_uom_qty > 0
                                 and gems_ar_product_tag in line.product_template_id.tag_ids
                                 and line.product_template_id.subscription_type == 'none'
                                 and line.jurisdiction_id.name == record.jurisdiction_id.name
                )

                ar_lines = subscriptions + order_line
                if ignore_legacy_order == 'True':
                    ar_lines = ar_lines.filtered(lambda line: not line.order_id.legacy_id)
                ar_lines.fulfillment_workflow_id._handle_ar_event()

        return res



