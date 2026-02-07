from odoo import models
from odoo.exceptions import ValidationError


class CgsOrderActionBase(models.AbstractModel):
    _name = 'cgs.order.action.base'
    _description = 'Abstract model for order wizard actions'

    def _validate_selections(self, order_ids):
        for order in order_ids:
            if order.state not in ['draft', 'sent']:
                raise ValidationError(
                    'Please ensure all selected orders are in either \'Quotation\' or \'Quotation Sent\' status.')
