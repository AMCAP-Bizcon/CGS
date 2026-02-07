from odoo import api, models, fields, _
from odoo.exceptions import ValidationError
from datetime import datetime


class ResPartner(models.Model):
    _inherit = "res.partner"

    def send_customer_statement(self):
        self.ensure_one()
        self.generate_customer_account_lines()
        template_id = self.env['ir.model.data']._xmlid_to_res_id(
            'cgs_customer_account_statement.cgs_send_customer_account_statement_ext', raise_if_not_found=False)
        compose_form = self.env.ref('mail.email_compose_message_wizard_form', False)
        ctx = dict(
            default_model=self._name,
            default_res_id=self.id,
            default_use_template=bool(template_id),
            default_template_id=template_id,
            default_composition_mode='comment',
            custom_layout='mail.mail_notification_light',
            force_email=True,
            model_description='Account Statement'
        )
        return {
            'name': _('Compose Email'),
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'mail.compose.message',
            'views': [(compose_form.id, 'form')],
            'view_id': compose_form.id,
            'target': 'new',
            'context': ctx,
        }
