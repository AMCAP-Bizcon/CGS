import logging
import time
import uuid
from odoo import models, fields
from odoo.addons.cgs.const import THIRTEEN_MINUTES

_logger = logging.getLogger(__name__)


class CgsProject(models.Model):
    _inherit = 'cgs.project'

    def action_trigger_gems_audit_event(self):
        _logger.info(f'CGS Project action triggered gems_audit_event {self.display_name}')
        ctx = {
            "use_background_job": True,
            "name": 'Send Audit Results To Gems',
            "link_id": f'{uuid.uuid4()}_{self.id}',
            "record_model_id": self
        }
        self.with_context(ctx).with_delay()._send_audit_lines_to_gems(initiated=fields.Datetime.now())

    def _send_audit_lines_to_gems(self, initiated):
        start = time.time()
        for fulfillment in self.order_ids.audit_fulfillment_lines.filtered(lambda item: (not item.gems_synced_date or item.gems_synced_date < initiated)):
            fulfillment.handle_audit_event()
            if (time.time() - start) > THIRTEEN_MINUTES:
                self.with_delay()._send_audit_lines_to_gems(initiated=initiated)
                return
