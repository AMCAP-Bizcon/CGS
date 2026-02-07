from odoo import api, models


class MailMail(models.Model):
    _inherit = 'mail.mail'

    @api.model_create_multi
    def create(self, values_list):
        result = super().create(values_list)
        for record in result:
            recipient = record.recipient_ids.user_ids
            if not recipient:
                related_document = self.env[record.model]
                if callable(
                    getattr(related_document, "get_payment_base_url", None)
                ):
                    payment_base_url = related_document.get_payment_base_url()
                    record.body_html = result.body_html.replace(
                        self.get_base_url(), payment_base_url
                    )
        return result
