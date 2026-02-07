from odoo import models, fields, api
from odoo.exceptions import ValidationError
import re
import logging

_logger = logging.getLogger(__name__)

class CGSRoutingRuleMailingList(models.Model):
    _name = 'cgs.routing.rule.mailinglist'
    _description = 'CGS Routing Rule Mailing List'
    _rec_name = 'email'
    _inherit = ['cgs.routing.audit.logs.mixin']
    _fields_to_track = {"first_name", "last_name", "is_company", "company_name"}

    account_id = fields.Many2one('res.partner', string="Account", required=True)
    email = fields.Char(string="Email", required=True)

    first_name = fields.Char("First Name")
    last_name = fields.Char("Last Name")
    is_company = fields.Boolean("Company/Department")
    company_name = fields.Char("Name")

    _sql_constraints = [
        ('unique_email_per_account', 'UNIQUE(account_id, email)',
         'This email already exists for this account. Please use a different email.'),
    ]

    @api.constrains('email')
    def _check_email_format(self):
        email_regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        for record in self:
            if record.email and not re.match(email_regex, record.email):
                raise ValidationError(f"Invalid email format: '{record.email}'")

    def action_save_edit(self):
        """Close modal after user is done with editing and clicks save."""

        return {'type': 'ir.actions.act_window_close'}









