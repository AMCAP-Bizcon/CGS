import logging
from odoo import models, fields, api, exceptions
from ..tools import Events

_logger = logging.getLogger(__name__)

class EntitySupportingDocument(models.Model):
    _inherit = 'cgs.entity.supporting.document'

    @api.model_create_multi
    def create(self, vals):
        result = super().create(vals)
        result._handle_event()
        return result

    def write(self, vals):
        result = super().write(vals)
        if result and set(vals.keys()) - {'fulfillment_workflow_id', 'entity_id'} \
                and not self._context.get('bypass_event'):
            self._handle_event()
        return result

    def _handle_event(self):
        for record in self:
            if record.client_prepared:
                continue
            try:
                event = Events.get("SupportingDocument", record)
                if event.should_be_sent():
                    Events.publish(event)
                    record.with_context(bypass_event=True).write({
                        'gems_date_sent': fields.Datetime.now()
                    })
            except Exception as e:
                _logger.error(f'Unable to send gems supporting document event {e}')
