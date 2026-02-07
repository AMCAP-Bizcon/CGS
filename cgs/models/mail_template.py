from odoo import models, fields

class MailTemplate(models.Model):
    _inherit = 'mail.template'

    active = fields.Boolean(default=True, help="If unchecked, the template will be hidden and not available for use.")
