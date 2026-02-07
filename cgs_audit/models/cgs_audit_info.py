from odoo import fields, models, api


class CgsAuditInfo(models.Model):
    _name = 'cgs.audit.info'
    _description = 'Storing the unit level information for audit order lines.'

    entity_name = fields.Char(string='Entity Name')
    entity_type = fields.Selection(string='Entity Type',selection='_get_type_values')
    entity_id = fields.Many2one('cgs.entity', string='Entity', readonly=True)
    matter_number = fields.Char(string='Matter Number', readonly=True)
    jurisdiction_id = fields.Many2one('product.template.attribute.value', string='Jurisdiction', readonly=True)
    state_id = fields.Many2one('res.country.state', compute='_compute_state_id', store=True)
    filing_type = fields.Selection([('domestic', 'Domestic'), ('foreign', 'Foreign')])
    order_id = fields.Many2one('sale.order')
    order_line_id = fields.Many2one('sale.order.line')
    state_file_number = fields.Char()
    date_of_formation = fields.Date()
    date_of_qualification = fields.Date()
    forced_name = fields.Char()

    audit_services = fields.Many2many(
        'product.template',
        string='Audit Services'
    )

    @api.depends('jurisdiction_id')
    def _compute_state_id(self):
        for record in self:
            state = self.env['res.country.state'].search([('name', '=', record.jurisdiction_id.name)], limit=1)
            record.state_id = state.id if state else None

    def _get_type_values(self):
        entity_model = self.env['cgs.entity']
        return entity_model._get_type_values()
