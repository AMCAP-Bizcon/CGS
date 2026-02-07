from odoo import models


class StripeAPIMixin(models.AbstractModel):
    _inherit = "stripe.api.mixin"

    def get_stripe_secret_key(self):
        """
        Override with sudo
        """
        return super(StripeAPIMixin, self.sudo()).get_stripe_secret_key()
