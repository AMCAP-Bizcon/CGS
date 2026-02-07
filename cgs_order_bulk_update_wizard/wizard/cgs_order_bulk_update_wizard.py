import logging
from odoo import models, fields
from odoo.addons.cgs_order_bulk_update_wizard.const import ORDER_BULK_UPDATE_TEMPLATE_SELECTION, UCC_BULK_UPDATE_OPTIONS
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)


class CgsOrderBulkUpdateWizard(models.TransientModel):
    _name = 'cgs.order.bulk.update.wizard'
    _description = 'Order Bulk Update Wizard'

    order_bulk_update_template = fields.Selection(
        required=True,
        string='Action (Type of bulk update)',
        selection='_get_order_bulk_update_template_selection'
    )
    order_id = fields.Many2one('sale.order', compute='_compute_selected_order_id', store=True)
    is_ucc_action = fields.Boolean(compute='_compute_is_ucc_action', default=False)

    search_term_wizard_id = fields.One2many('cgs.order.bulk.update.wizard.search_term', 'wizard_id')
    timeframe_wizard_id = fields.One2many('cgs.order.bulk.update.wizard.timeframe', 'wizard_id')
    order_lines_wizard_id = fields.One2many('cgs.order.bulk.update.wizard.select_order_lines', 'wizard_id')

    def _get_order_bulk_update_template_selection(self):
        active_order = self.env['sale.order'].browse(self._context.get('active_id'))
        if active_order.state in ('draft', 'sent'):
            return ORDER_BULK_UPDATE_TEMPLATE_SELECTION
        else:
            return [
                item for item in ORDER_BULK_UPDATE_TEMPLATE_SELECTION if item[0] != 'delete'
            ]

    def _compute_selected_order_id(self):
        for record in self:
            if self._context.get('active_id'):
                active_order = self.env['sale.order'].browse(self._context.get('active_id'))
                record.order_id = active_order.id

    def _compute_is_ucc_action(self):
        for record in self:
            if record.order_bulk_update_template in UCC_BULK_UPDATE_OPTIONS:
                record.is_ucc_action = True
            else:
                record.is_ucc_action = False

    def _navigate_order_lines(self, context=None):
        return self._navigate('Select: Order Line Items', 'cgs.order.bulk.update.wizard.select_order_lines',
                              self.order_lines_wizard_id, context)

    def action_next(self):
        context = self._context.copy()
        context['default_wizard_id'] = self.id
        context['action_type'] = self.order_bulk_update_template
        context['is_ucc_action'] = self.is_ucc_action
        if not self.order_id:
            self._compute_selected_order_id()
        return self._navigate_order_lines(context)

    def _navigate_update_type_selection(self):
        return self._navigate('Bulk update', 'cgs.order.bulk.update.wizard', self)

    def _navigate_template_value_entry(self):
        if not self.order_lines_wizard_id.order_line_ids:
            raise ValidationError("Please select at least one line item")

        if self.order_bulk_update_template == 'search_term':
            return self._navigate('Bulk update: Search Term/Reference', 'cgs.order.bulk.update.wizard.search_term',
                                  self.search_term_wizard_id)
        if self.order_bulk_update_template == 'timeframe':
            return self._navigate('Bulk update: Timeframe', 'cgs.order.bulk.update.wizard.timeframe',
                                  self.timeframe_wizard_id)

        _logger.info("Bulk update %r is to be implemented" % self.order_bulk_update_template)
        raise ValidationError("Bulk update %r is to be implemented" % self.order_bulk_update_template)

    def _navigate(self, name, model, res_id, context=None):
        if not context:
            context = self._context.copy()

        view_params = {
            'name': name,
            'view_mode': 'form',
            'view_type': 'form',
            'res_model': model,
            'type': 'ir.actions.act_window',
            'target': 'new',
            'context': context
        }

        if res_id:
            view_params['res_id'] = res_id.id

        return view_params
