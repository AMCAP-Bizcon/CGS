from odoo import fields, models


class CgsSopGovDocsSetting(models.Model):
    _name = "cgs.sop.gov.docs.setting"
    _description = "Account and Company SOP/Gov docs settings"

    name = fields.Char(string='Setting Name', translate=True, required=True)
    value = fields.Char(string='Setting Value', translate=True, required=True)
    company_id = fields.Many2one('res.company', string='Company', default=False)
    type = fields.Char(string='Setting Type', translate=True, required=True)
    description = fields.Char(string='Description', translate=True, required=True)
    active = fields.Boolean(default=True)
