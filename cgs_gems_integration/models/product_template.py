from odoo import fields, models, api


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    is_gems_ar = fields.Boolean(compute='_compute_is_gems_ar')

    def _compute_is_gems_ar(self):
        tag = self.env.ref('cgs.gems_ar_sync')
        for record in self:
            record.is_gems_ar = tag.name in record.tag_ids.mapped('name')