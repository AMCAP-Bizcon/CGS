from odoo import api, models, fields
from odoo.exceptions import ValidationError


class EntityDba(models.Model):
    _name = 'cgs.entity.dba'
    _description = 'Entity DBA'

    name = fields.Char(string='DBA')

    entity_id = fields.Many2one('cgs.entity', string='Entity', required=True)

    order_line_id = fields.One2many('sale.order.line', 'dba_id')
    item_number = fields.Char(related='order_line_id.item_number')

    # The state level jurisdiction associated with the DBA registration
    jurisdiction_id = fields.Many2one('res.country.state', string='Jurisdiction', required=True,
                                      domain=[('country_id.name', '=', 'United States')])

    # The jurisdiction that was selected at the order line item level.  This may be more local than a state
    # if a state requires county or city level dba registration
    jurisdiction_ptav_id = fields.Many2one(related='order_line_id.jurisdiction_id')

    posted_date = fields.Date()

    authority_type = fields.Selection(required=True, default='state', selection=[
        ('state', 'State'),
        ('city', 'City'),
        ('county', 'County'),
    ])

    status = fields.Selection(required=True, default='active', selection=[
        ('pending', 'Pending'),
        ('active', 'Active'),
        ('cancelled', 'Cancelled'),
    ])

    authority = fields.Char(compute='_get_authority', store=True)

    authority_char = fields.Char(string='Authority')

    authority_county = fields.Selection(selection='_get_county_values')

    expiration_date = fields.Date()

    is_filing_required = fields.Boolean(default=False, store=False)
    is_county_only = fields.Boolean(default=False, compute='_compute_is_county_only', store=False)

    no_expiration = fields.Boolean(string='DBA does not expire', default=False)

    account_id = fields.Many2one('res.partner', related='entity_id.account_id')

    pa_address = fields.Many2one(
        'res.partner',
        string='Principal Address',
        domain="[('parent_id', '=', account_id), ('cgs_type', '=', 'address')]"
    )

    ma_address = fields.Many2one(
        'res.partner',
        string='Mailing Address',
        domain="[('parent_id', '=', account_id), ('cgs_type', '=', 'address')]"
    )

    def _create_from_order(self, order, line):

        values = {
            'entity_id': order.entity_id.id,
            'status': 'pending'
        }

        if line.jurisdiction_id.name.lower().startswith('delaware'):
            # Some state level jurisdictions require dba filings at the county or city level.
            # The focus of the implementation thus far has been DE services, so we are calculating
            # the localized authority values for DE (they can also be manually set).
            # This will have to be updated or refactored in the future
            # to support a small number of other jurisdictions that require localized dba filings
            self._get_local_values_de(values, line.jurisdiction_id)
        else:
            state_jurisdiction = line._get_juridsiction()
            if state_jurisdiction:
                values['jurisdiction_id'] = state_jurisdiction.id

        line.dba_id = self.env['cgs.entity.dba'].create(values)

    def _get_local_values_de(self, values, jurisdiction_ptav_id):
        state_jurisdiction = self.env['res.country.state'].search([('code', '=', 'DE')])
        values['jurisdiction_id'] = state_jurisdiction.id
        values['is_county_only'] = True
        values['authority_type'] = 'county'

        name = jurisdiction_ptav_id.name.lower()
        if 'kent' in name:
            values['authority_county'] = 'Kent'
        elif 'new castle' in name:
            values['authority_county'] = 'New Castle'
        elif 'sussex' in name:
            values['authority_county'] = 'Sussex'




    @api.depends('jurisdiction_id')
    def _compute_is_county_only(self):
        for dba in self:
            if dba.jurisdiction_id.code == 'DE':
                dba.is_county_only = True
            else:
                dba.is_county_only = False

    @api.onchange('jurisdiction_id')
    def _on_change_jurisdiction(self):
        for dba in self:
            if dba.jurisdiction_id.code == 'DE':
                dba.authority_type = 'county'
                dba.is_county_only = True
                dba.authority_char = ''
            else:
                dba.authority_type = 'state'
                dba.is_county_only = False
                dba.authority_county = ''
            dba._get_authority()

    @api.onchange('no_expiration')
    def _on_change_jurisdiction(self):
        for dba in self:
            dba.expiration_date = None

    @api.depends('authority_county', 'authority_char')
    def _get_authority(self):
        for dba in self:
            if dba.is_county_only:
                dba.authority = dba.authority_county
                dba.authority_type = 'county'
            else:
                dba.authority = dba.authority_char

    def _get_county_values(self):
        selections = [('Kent', 'Kent'), ('New Castle', 'New Castle'), ('Sussex', 'Sussex')]
        return selections

    @api.constrains('posted_date', 'expiration_date')
    def _validate_dates(self):
        for record in self:
            if record.posted_date and record.expiration_date:
                if record.expiration_date <= record.posted_date:
                    raise ValidationError(
                        "Please ensure each DBA's expiration date is after the posted date.")
