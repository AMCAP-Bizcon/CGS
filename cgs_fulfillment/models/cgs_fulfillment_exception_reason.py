from odoo import models, fields


class CgsExceptionReason(models.Model):
    _name = 'cgs.fulfillment.exception.reason'
    _description = 'CGS Exception Reason'
    _order = 'display_order asc, id asc'

    code = fields.Char(string='Code', required=True, index=True, readonly=False)
    text_code = fields.Char(string='Text Code', required=True, index=True, readonly=False)
    name = fields.Char(string='Name', required=True, readonly=False)
    display_name = fields.Char(string='Display Name', compute='_compute_display_name', store=False, readonly=True)
    email_text = fields.Text(string='Email Text', readonly=False)
    display_order = fields.Integer(string='Display Order', required=True, readonly=False)
    required_url = fields.Boolean(default=False)
    def _compute_display_name(self):
        for record in self:
            record.display_name = f'({record.code}) {record.name}'
