from odoo import models


class EntityUnit(models.Model):
    _inherit = 'cgs.entity.unit'

    def _log_state_file_number_change(self, **kwargs):
        res = super(EntityUnit, self)._log_state_file_number_change(**kwargs)
        for fulfillment in self.get_fulfillment_records():
            fulfillment.message_post(**kwargs)
        return res

    def get_fulfillment_records(self):
        # Get all models that implement `cgs.fulfillment.base` mixin.
        for model in self.env["cgs.fulfillment.base"].get_fulfillment_models():
            # Exclude no mail.threads.
            if hasattr(model, "message_post"):
                # Ger records related with self if any.
                for record in model.search([("parent_id.entity_unit_id", "in", self.ids)]):
                    yield record

    def write(self, vals):
        result = super(EntityUnit, self).write(vals)
        if vals.get('next_filing_date'):
            fulfillment_units = self.env['cgs.fulfillment.unit'].search([
                ('entity_unit_id','in',self.ids),
                ('due_date','=',False),
                # Exclude canceled lines since they can't be modified.
                ('status', 'not in', ('cancelled', 'complete', 'ready_for_delivery', 'waiting_for_state')),
            ]).filtered('is_due_date_required')
            # FIXME: There is an `ensure_one()` sentence in the cgs.fulfillment.unit
            #  model that prevent us from update multiple records at once.
            #  See odoo-dev/custom-addons/cgs_fulfillment/models/cgs_fulfillment_unit.py:203
            for fulfillment in fulfillment_units:
                fulfillment.due_date = vals['next_filing_date']
        return result