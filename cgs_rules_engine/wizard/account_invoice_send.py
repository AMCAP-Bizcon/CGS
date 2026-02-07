from odoo import api, fields, models, Command


class MailComposeMessage(models.TransientModel):
    _inherit = 'mail.compose.message'

    email_to = fields.Text('To', help='Message recipients (emails)')
    email_cc = fields.Char('Cc', help='Carbon copy message recipients')

    def get_mail_values(self, res_ids):
        result = super().get_mail_values(res_ids)

        if result and self.template_id and self.model == 'account.move':
            # Apply routing rules logic for account.move model (Invoices)
            if self.composition_mode == 'mass_mail':
                for res_id, mail_values in result.items():
                    record = self.env[self.model].browse(res_id)

                    # Apply routing rules only for routing-enabled invoices
                    if not record.is_routing_rule_enable:
                        continue

                    routing_rules_data = record.get_routing_data()
                    # Use routing rule recipients
                    mail_values["email_to"] = routing_rules_data.get("email_to") or self.email_to
                    mail_values["email_cc"] = routing_rules_data.get("email_cc") or self.email_cc

                    # Handle attachments based on routing rule delivery options
                    # Clear PDF attachment if not in delivery options
                    if not routing_rules_data.get("pdf"):
                        mail_values["attachment_ids"] = []
                    # Add CSV attachment if in delivery options
                    if routing_rules_data.get("csv"):
                        csv = record.get_invoice_csv_report(replace_if_exist=False)
                        if not mail_values.get("attachment_ids"):
                            mail_values["attachment_ids"] = []
                        mail_values["attachment_ids"].append((4, csv.id))
            
            # Set email_to/cc from wizard when sending email from a single Invoice
            else:
                for res_id, mail_values in result.items():
                    mail_values["email_to"] = self.email_to
                    mail_values["email_cc"] = self.email_cc
        
        return result


class AccountInvoiceSend(models.TransientModel):
    _inherit = "account.invoice.send"

    is_routing_rule_enable = fields.Boolean()

    @api.onchange("invoice_ids")
    def onchange_invoice_ids(self):
        self.is_routing_rule_enable = len(self.invoice_ids) == 1 and self.invoice_ids.is_routing_rule_enable

    @api.onchange('template_id')
    def onchange_template_id(self):
        super().onchange_template_id()
        if len(self.invoice_ids) == 1 and self.is_routing_rule_enable:
            # Prevent the Fake Ids "NewId" from onchange handlers.
            origin_invoice = self.invoice_ids._origin
            routing_rules_data = origin_invoice.get_routing_data()
            # Use routing rule recipients if available, otherwise keep wizard values
            self.email_to = routing_rules_data.get("email_to") or self.email_to
            self.email_cc = routing_rules_data.get("email_cc") or self.email_cc
            # Clear partner_ids to use only routing rule recipients (GALAXY-3923)
            self.partner_ids = False
            if not routing_rules_data.get("pdf"):
                self.attachment_ids = False
            if routing_rules_data.get("csv"):
                csv = origin_invoice.get_invoice_csv_report(replace_if_exist=False)
                # Prevent duplicated attachments.
                if not self.attachment_ids or csv not in self.attachment_ids._origin:
                    self.attachment_ids += csv

    def _send_email(self):
        # Clear partner_ids to prevent duplicate emails to followers when routing rules are enabled.
        # In 'comment' mode, Odoo sends to BOTH email_to AND partner_ids (followers).
        # By clearing partner_ids, we ensure only email_to recipients receive the email.
        if len(self.invoice_ids) == 1 and self.invoice_ids.is_routing_rule_enable:
            if self.composer_id.partner_ids:
                self.composer_id.partner_ids = [Command.clear()]
        return super()._send_email()
