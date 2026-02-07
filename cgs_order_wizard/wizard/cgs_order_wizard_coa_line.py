from odoo import fields, models, api

class CgsOrderWizardCoaLine(models.TransientModel):
    _name = 'cgs.order.wizard.coa.line'

    coa_wizard_id = fields.Many2one('cgs.order.wizard.coa')
    entity_id = fields.Many2one('cgs.entity', string="Entity Name")
    matter_number = fields.Char()
    domestic_jurisdiction_id = fields.Many2one('res.country.state', string="Domestic Jurisdiction")
    foreign_jurisdiction_ids = fields.Many2many('res.country.state', string="Foreign Jurisdiction")
    filing_speed_id = fields.Many2one('product.attribute.value', string="Filing Speed")
