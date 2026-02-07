import logging
from odoo import models, fields, api

_logger = logging.getLogger(__name__)


class CgsAutomationResult(models.Model):
    _name = 'cgs.automation.result'
    _description = 'Success and failure results related to the execution of an automated processes.'
    _check_company_auto = True

    unit_ids = fields.Many2many('cgs.entity.unit', required=False)
    entity_id = fields.Many2one('cgs.entity', required=False)

    company_id = fields.Many2one(related='entity_id.company_id', string='Company', store=False, readonly=True)

    result = fields.Char(required=True)
    details = fields.Text(required=True)

    order_id = fields.Many2one('sale.order')

    type = fields.Char(store=True)
    account_id = fields.Many2one(related='entity_id.account_id')

    def _save_result(self, type, entity, result, details, units=None, order=None):
        if result == 'Success':
            _logger.info(details)
        else:
            _logger.warning(details)

        vals = {
            'type': type,
            'result': result,
            'details': details
        }
        if units:
            unit_ids = list(map(lambda x: x.id, units))
            vals['unit_ids'] = unit_ids

        if order:
            vals['order_id'] = order.id

        if entity:
            vals['entity_id'] = entity.id

        result = self.env['cgs.automation.result'].create(vals)
