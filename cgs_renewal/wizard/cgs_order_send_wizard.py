from odoo import models

class CgsOrderSendWizard(models.TransientModel):
    _inherit = 'cgs.order.send.wizard'

    def _send_quote(self, quote):
        # Attempt to send the quote via new renewal logic.
        res = quote.action_send_mail(manual=True)

        # If email was sent successfully
        if res:
            # Update quote status to 'sent' and mark it as sent
            quote.update({"state": "sent", "sale_order_sent": True})
        else:
            # If new renewal logic is not needed, then go to the default behavior.
            return super()._send_quote(quote)
