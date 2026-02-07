from odoo.exceptions import UserError
from odoo import models


class StripeMotoCardLine(models.TransientModel):
    _inherit = "stripe.moto.card.line"

    def validate_payment_acquirer(self):
        """
        Override to check the payment acquirer with sudo()
        """
        return super(StripeMotoCardLine, self.sudo()).validate_payment_acquirer()
