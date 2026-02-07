from odoo import fields, models, api


class CgsProductTemplateTag(models.Model):
    _description = 'Cgs Product Template Tags'
    _name = 'cgs.product.template.tag'

    name = fields.Char(string='Tag Name', required=True, translate=True)
