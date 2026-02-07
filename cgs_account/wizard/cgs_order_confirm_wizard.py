from odoo import models, fields
from odoo.exceptions import ValidationError

from odoo.addons.cgs.const import QUOTE_NEEDS_PAYMENT_MULTIPLE_MSG


class CgsOrderConfirmWizard(models.TransientModel):
    _inherit = 'cgs.order.confirm.wizard'

    def _validate_selections(self, order_ids):
        super(CgsOrderConfirmWizard, self)._validate_selections(order_ids)
        for order in order_ids:
            if not order.check_payment():
                raise ValidationError(QUOTE_NEEDS_PAYMENT_MULTIPLE_MSG)
