from odoo import fields, models, api
from odoo.addons.cgs_order_wizard.const import FILING_TYPE_SELECTION
from odoo.addons.cgs.const import TIMEFRAME_SELECTION


class SearchTermRegardingInfo(models.Model):
    _name = 'search.term.regarding.info'
    _description = 'Search Term Regarding Information'

    search_term_id = fields.Many2one('search.term', string='Search Term')
    name = fields.Char(string='Search Reference')
    ucc_regarding_result = fields.Char(string='Search Result')
    ucc_regarding_from_date = fields.Date(string='From Date')
    ucc_regarding_through_date = fields.Date(string='Through Date')
    ucc_filing_type = fields.Selection(selection=FILING_TYPE_SELECTION)
    ucc_filing_date = fields.Date(string='Filing Date')
    ucc_filing_number = fields.Char(string='Filing Number')
    copies = fields.Selection(selection=[('yes', 'Yes'), ('no', 'No')])
    timeframe = fields.Selection(selection=TIMEFRAME_SELECTION, default=None, string='Timeframe')
