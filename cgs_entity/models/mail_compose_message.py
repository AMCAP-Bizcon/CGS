from odoo import models


class MailComposeMessage(models.TransientModel):
    _inherit = 'mail.compose.message'

    def _action_send_mail(self, auto_commit=False):
        # If there is a notice associated with the order, attach it to the quote email
        if self.model == 'sale.order' and self.template_id:
            order = self.env['sale.order'].browse(self.res_id)
            if order.state in ['draft', 'sent'] and order.notice_id:
                self.write({'attachment_ids': [(4, order.notice_id.attachment_id.id)]})

        return super(MailComposeMessage, self)._action_send_mail(auto_commit=auto_commit)
