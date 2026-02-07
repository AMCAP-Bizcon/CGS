from odoo import models, fields


class Partner(models.Model):
    _inherit = 'res.partner'

    is_gems_enabled = fields.Boolean(string='GEMS Sync Enabled', default=False, tracking=True)
    gems_account_id = fields.Integer(string='GEMS Account ID', tracking=True)

