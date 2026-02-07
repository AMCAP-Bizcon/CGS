from odoo import fields, models


class CgsBrandingSetting(models.Model):
    _name = "cgs.branding.setting"
    _description = "Account and Company Branding settings"

    name = fields.Char(string='Setting Name', translate=True, required=True)
    value = fields.Char(string='Setting Value', translate=True, required=True)
    company_id = fields.Many2one('res.company', string='Company', default=False)
    type = fields.Char(string='Setting Type', translate=True, required=True)
    active = fields.Boolean(default=True)
