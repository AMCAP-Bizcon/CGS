import uuid
import time

from odoo import fields, models
from odoo.tools import groupby
from operator import itemgetter
from odoo.addons.cgs.const import THIRTEEN_MINUTES
from odoo.addons.cgs_audit.const import VALID_AUDIT_STATUSES


class CgsFulfillmentStatus(models.TransientModel):
    _name = 'cgs.audit.fulfillment.bulk.review.wizard'
    _description = 'Audit Bulk Review wizard'

    skip_mismatching_lines = fields.Boolean(default=True)

    def action_bulk_review(self):
        line_ids = self._context.get('active_ids', [])
        fulfillment_lines = self.env['cgs.fulfillment.audit'].search([
            ('id', 'in', line_ids),
            ('audit_workflow_status', '=', '40_complete'),
            ('account_manager_reviewed', '!=', True)
        ])
        for order_id, group in groupby(fulfillment_lines, key=itemgetter("order_id")):
            wf_ids = [f.id for f in group]
            ctx = {
                "use_background_job": True,
                "name": f'Bulk Review Audit Lines',
                "link_id": f'{uuid.uuid4()}_{self.id}',
                "record_model_id": order_id,
            }
            self.with_context(ctx).with_delay()._process_bulk_review(line_ids=wf_ids)

    def _process_bulk_review(self, line_ids):
        time_limit = THIRTEEN_MINUTES
        start = time.time()
        selected_lines = self.env['cgs.fulfillment.audit'].search([
            ('id', 'in', line_ids),
            ('audit_workflow_status', '=', '40_complete'),  # Incomplete lines will be skipped
            ('account_manager_reviewed', '!=', True),  # Reviewed lines will be skipped
        ])
        for line in selected_lines:
            entity_id = line._get_entity()
            unit_id = line._get_entity_unit(entity_id)
            if line.audit_status in VALID_AUDIT_STATUSES:
                # If mismatch lines are to be skipped, no need to update entity else update entity and mark reviewed
                update_entity_and_unit = not self.skip_mismatching_lines
                if (line._check_entity_mismatch(entity_id, update_entity_and_unit)
                        or line._check_entity_unit_mismatch(unit_id, update_entity_and_unit)):
                    continue
            line.write({
                'account_manager_reviewed': True
            })
            if time_limit and (time.time() - start) > time_limit:
                self.with_delay()._process_bulk_review(line_ids=line_ids)
                return

