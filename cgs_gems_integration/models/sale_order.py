import logging
from odoo import models, fields, api, exceptions
from odoo.addons.cgs_gems_integration.const import (GEMS_ORDER_API_STATUSES, ORDER_API_STATUS_PENDING_SYNC_TO_GEMS,
                                                    ORDER_API_STATUS_DISABLED_FOR_GEMS_SYNC, ORDER_API_STATUS_PENDING_ENTITY_ID_ASSIGNMENT,
                                                    ORDER_API_STATUS_SENT_TO_GEMS, ORDER_API_STATUS_PENDING_RESYNC_WITH_GEMS)
from ..tools import Events

_logger = logging.getLogger(__name__)

class SaleOrder(models.Model):
    _inherit = 'sale.order'

    gems_account_id = fields.Integer(related='entity_id.account_id.gems_account_id')
    gems_date_sent = fields.Datetime(string="Date Sent to GEMS")
    gems_order_id = fields.Char(string='Gems Order ID')
    cosmos_client_id = fields.Char(string='Cosmos Client ID')
    is_gems_enabled = fields.Boolean(compute='_compute_gems_enabled')
    gems_order_api_status = fields.Selection(GEMS_ORDER_API_STATUSES, string='Order API Status', tracking=True)
    is_gems_entity_enabled = fields.Boolean(related='entity_id.is_gems_enabled')

    @api.depends('entity_id.is_gems_enabled', 'entity_id.gems_entity_id')
    def _compute_gems_enabled(self):
        for record in self:
            record.is_gems_enabled = record.entity_id.is_gems_enabled and record.entity_id.gems_entity_id

    def _default_order_api_status(self):
        if self.entity_id.is_gems_enabled and not self.entity_id.gems_entity_id:
            return ORDER_API_STATUS_PENDING_ENTITY_ID_ASSIGNMENT[0]
        if not self.is_gems_enabled:
            return ORDER_API_STATUS_DISABLED_FOR_GEMS_SYNC[0]
        else:
            return ORDER_API_STATUS_PENDING_SYNC_TO_GEMS[0]

    @api.model_create_multi
    def create(self, vals):
        res = super(SaleOrder, self).create(vals)
        for record in res:
            record.write({
                "gems_order_api_status": record._default_order_api_status()
            })
        return res

    def write(self, vals):
        res = super(SaleOrder, self.with_context(send_gems_ar_event=bool(vals.get('order_line', False)))).write(vals)
        '''Trigger Gems order resync if-
            1. order is cancelled
            2. new line is added on existing order
        '''
        if vals.get('state') in ['cancel'] or vals.get('order_line'):
            self._handle_event()

        return res

    def _complete_confirm(self, order_source=None):
        res = super(SaleOrder, self)._complete_confirm(order_source)
        self._handle_event()

        workflows = self.order_line.fulfillment_workflow_id
        workflows._handle_ar_event()
        return res

    def _handle_event(self, resync=False):
        order_api_pending_status = ORDER_API_STATUS_PENDING_RESYNC_WITH_GEMS[0] if resync else ORDER_API_STATUS_PENDING_SYNC_TO_GEMS[0]
        for record in self:
            try:
                event = Events.get('Order', record)
                if event.should_be_sent():
                    record.write({
                        'gems_order_api_status': order_api_pending_status
                    })
                    Events.publish(event)
                    record.write({
                        'gems_order_api_status': ORDER_API_STATUS_SENT_TO_GEMS[0],
                        'gems_date_sent': fields.Datetime.now()
                    })
            except Exception as e:
                _logger.error(f'Unable to send gems order event {e}', e)

