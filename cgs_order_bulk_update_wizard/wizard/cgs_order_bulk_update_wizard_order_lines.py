import logging
from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.addons.cgs_order_wizard.const import UCC_COPY

_logger = logging.getLogger(__name__)


class CgsOrderBulkUpdateWizardOrderLines(models.TransientModel):
    _name = "cgs.order.bulk.update.wizard.select_order_lines"
    _inherit = "cgs.order.bulk.update.wizard.base"
    _description = "Order Lines Selection"

    is_ucc_action = fields.Boolean(related='wizard_id.is_ucc_action')
    order_line_ids = fields.Many2many('sale.order.line',  'cgs_order_bulk_update_order_line_rel', 'wizard_id',
                                      'order_line_id', domain=lambda self: self._get_order_line_domain())

    @api.onchange('is_ucc_action')
    def _get_order_line_domain(self):
        wizard_id = self.wizard_id or self.env['cgs.order.bulk.update.wizard'].browse(self._context.get('default_wizard_id'))
        domain = [
            ('order_id', '=', wizard_id.order_id.id),
            ('display_type', '!=', 'line_section'),
            ('product_uom_qty', '>', 0)
        ]
        if wizard_id.is_ucc_action:
            domain += [
                ('product_id.product_tmpl_id.fulfillment_model', '=', 'cgs.fulfillment.ucc'),
                ('product_id.product_tmpl_id.name', '!=', UCC_COPY)
            ]
        return domain

    def action_next(self):
        return self.wizard_id._navigate_template_value_entry()

    def action_delete(self):
        if (self.wizard_id.order_bulk_update_template != 'delete'
                or self.wizard_id.order_id.state not in ('draft', 'sent')):
            raise ValidationError("Operation not permitted")
        if not self.order_line_ids:
            raise ValidationError("Please select at least one line item")
        for line in self.order_line_ids:
            _logger.info("Bulk update deleting line: %r" % line.item_number)
            line.unlink()
        self.wizard_id.order_id._group_lines()

    def action_previous(self):
        return self.wizard_id._navigate_update_type_selection()
