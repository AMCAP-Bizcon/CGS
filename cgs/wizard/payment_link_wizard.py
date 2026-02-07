from odoo import _, api, fields, models
from werkzeug import urls


class PaymentLinkWizard(models.TransientModel):
    _name = "payment.link.wizard"
    _inherit = "payment.link.wizard"

    def _generate_link(self):
        for payment_link in self:
            super()._generate_link()
            related_document = self.env[payment_link.res_model].browse(payment_link.res_id)
            if callable(getattr(related_document, 'get_payment_base_url', None)):
                payment_base_url = related_document.get_payment_base_url()
                payment_link.link = payment_link.link.replace(related_document.get_base_url(), payment_base_url)
