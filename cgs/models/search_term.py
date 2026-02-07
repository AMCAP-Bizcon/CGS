from odoo import fields, models, api


class SearchTerm(models.Model):
    _name = 'search.term'
    _description = 'Search Term'

    name = fields.Char(string='Search Term')
    sale_order_line_id = fields.One2many('sale.order.line', 'search_term_id')
    search_term_info_id = fields.One2many('search.term.regarding.info', 'search_term_id')
