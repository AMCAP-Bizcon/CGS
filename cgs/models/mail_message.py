from odoo import models, fields


class MailComposer(models.TransientModel):
    _inherit = 'mail.compose.message'

    partner_ids = fields.Many2many(required=True, string='Recipients')

    def get_mail_values(self, res_ids):
        result = super(MailComposer, self).get_mail_values(res_ids)
        custom_layout = self.env.context.get("custom_layout")
        if self.composition_mode == 'mass_mail' and result and self.template_id and self.model == 'account.move' and custom_layout:
            # In mass_mail mode, the custom_layout is not applied initially
            # to improve performance and efficiency. After computing the necessary values,
            # the email body is encapsulated, and the custom_layout is added
            # to the body_html of the email.
            for res_id, mail_values in result.items():
                record = self.env[self.model].browse(res_id)
                body_html = mail_values.get('body_html', '')
                subject = mail_values.get('subject', '')
                model_description = self.env['ir.model']._get(self.model).display_name
                model_description = {
                    'out_invoice': 'Invoice',
                    'in_invoice': 'Vendor Bill',
                    'out_refund': 'Credit Note',
                    'in_refund': 'Vendor Credit Note',
                }.get(record.move_type, model_description)
                # Render the email body using the custom layout and pass the contextual values
                mail_values['body_html'] = self.template_id._render_encapsulate(
                    layout_xmlid=custom_layout,
                    html=body_html,
                    add_context={
                        'model_description': model_description,
                        'message': self.env['mail.message'].sudo().new(dict(body=body_html, subject=subject, record_name=record.name)),
                        # This variable is what causes the share_url to be generated with the access token in the
                        # paynow template
                        'notification_is_customer': True
                    },
                    context_record=record
                )
        return result


class AccountInvoiceSend(models.TransientModel):
    _inherit = 'account.invoice.send'

    partner_ids = fields.Many2many(related='composer_id.partner_ids', required=False, readonly=False)