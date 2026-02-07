from odoo import fields, models, api
from odoo.exceptions import ValidationError
from odoo.addons.cgs.const import TIMEFRAME_SELECTION


class CgsOrderWizardSearchTerms(models.TransientModel):
    _name = 'cgs.order.wizard.search.terms'
    _description = 'Search Terms '

    search_term = fields.Char(string='Search Term')
    search_reference = fields.Char(string='Search Reference', readonly=False)
    from_date = fields.Date(string='From Date', readonly=False)
    through_date = fields.Date(string='Through Date', readonly=False)
    wizard_service_id = fields.Many2one('cgs.order.wizard.service', string='Wizard Service')
    timeframe = fields.Selection(selection=TIMEFRAME_SELECTION, string='Timeframe', readonly=False)


    @api.onchange('from_date', 'through_date')
    def _onchange_date(self):
        for record in self:
            if record.from_date and record.through_date:
                if record.from_date >= record.through_date:
                    raise ValidationError("Through Date must be greater than From Date.")

