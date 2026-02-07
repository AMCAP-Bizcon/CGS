from odoo import api, models, fields, exceptions
from odoo.addons.cgs_fulfillment.const import DBA_FILING_TYPE, DBA_TERM, DBA_SIGNATURE_REQUIREMENT, DBA_ADDRESS_REQUIREMENT, DBA_NAME_AVAILABILITY

class CgsDBARules(models.Model):
    _name = 'cgs.dba.rules'

    name = fields.Char(compute='_compute_name', store=True, tracking=True)

    jurisdiction_id = fields.Many2one('res.country.state', string='State', required=True,
                                      domain=[('country_id.name', '=', 'United States')])

    filing_type = fields.Selection(
        selection=DBA_FILING_TYPE,
        string="Filing Type",
        required=True
    )

    term = fields.Selection(
        selection=DBA_TERM,
        string="Term"
    )

    signature_requirement = fields.Selection(
        selection=DBA_SIGNATURE_REQUIREMENT,
        string="Signature Requirement"
    )

    address_requirement = fields.Selection(
        selection=DBA_ADDRESS_REQUIREMENT,
        string="Address Requirement"
    )

    name_availability = fields.Selection(
        selection=DBA_NAME_AVAILABILITY,
        string="Name Availability"
    )

    original_signature = fields.Boolean(string='Original Signature')

    notes = fields.Text(string='Notes')

    @api.depends('jurisdiction_id', 'filing_type')
    def _compute_name(self):
        #get display name for filing_types
        filing_types = dict(self._fields["filing_type"]._description_selection(self.env))
        for record in self:
            record.name = f'{record.jurisdiction_id.name} - {filing_types.get(record.filing_type)}'
