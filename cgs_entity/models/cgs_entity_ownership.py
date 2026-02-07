from odoo import models, fields, api


class EntityOwnership(models.Model):
    _name = 'cgs.entity.ownership'
    _description = 'Ownership Contact'
    _check_company_auto = True

    classification_id = fields.Many2one('cgs.entity.ownership.classification', string='Class',
                                        required=True, ondelete='cascade')
    series = fields.Char(related="classification_id.series", store=False, readonly=True)
    account_id = fields.Many2one(related="entity_id.account_id", store=True)
    entity_id = fields.Many2one(related='classification_id.entity_id', store=True, readonly=False, ondelete='cascade')

    company_id = fields.Many2one(related='entity_id.company_id', string='Company', store=True, readonly=False)

    owner_id = fields.Many2one('res.partner', string='Owner', required=True)
    status = fields.Selection(default='active', string='Status', required=True,
                              selection=[('active', 'Active'), ('inactive', 'Inactive')])

    units_shares_issued = fields.Integer(string='Units/Shares Issued', tracking=True)

    percentage = fields.Float(string='Ownership Percentage', tracking=True)
    owner_type = fields.Selection(string='Owner Type', selection=[
        ('person', 'Person'),
        ('company', 'Company'),
        ('other', 'Other'),
    ], required=True, tracking=True)

    date_issued = fields.Date(string='Date Issued', tracking=True)
    date_canceled = fields.Date(string='Date Canceled', tracking=True)
    nationality = fields.Char(string='Nationality', tracking=True)
    tax_id = fields.Char(string='Tax ID', tracking=True)
    notes = fields.Text(string='Notes', tracking=True)
