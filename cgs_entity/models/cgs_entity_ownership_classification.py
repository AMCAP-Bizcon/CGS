from odoo import models, fields, api


class EntityOwnershipClassification(models.Model):
    _name = 'cgs.entity.ownership.classification'
    _description = 'Entity Ownership Classification'
    _check_company_auto = True

    account_id = fields.Many2one(related="entity_id.account_id", store=True)
    entity_id = fields.Many2one('cgs.entity', string='Entity', required=True, tracking=True)

    ownership_ids = fields.One2many('cgs.entity.ownership', 'classification_id', string='Contact', tracking=True)

    company_id = fields.Many2one(related='entity_id.company_id', string='Company', store=True, readonly=False)

    name = fields.Char(string='Class', tracking=True, required=True)

    series = fields.Char(tracking=True, string='Unit Number/Series')

    par_value = fields.Float(digits=(16, 6), tracking=True)

    units_shares_authorized = fields.Integer(string='Units/Shares Authorized', tracking=True)

    units_shares_issued = fields.Integer(string='Units/Shares Issued', tracking=True)

    units_shares_outstanding = fields.Integer(string='Units/Shares Outstanding', store=False, compute='_compute_units_shares_outstanding')

    hide_ownership_par_value = fields.Boolean(store=False, compute='_compute_ownership_par_value')
    ownership_authorized_units_shares_required = fields.Boolean(store=False, compute='_compute_ownership_par_value')

    @api.depends('units_shares_authorized', 'units_shares_issued')
    def _compute_units_shares_outstanding(self):
        for record in self:
            record.units_shares_outstanding = record.units_shares_authorized
            if record.units_shares_issued:
                record.units_shares_outstanding = record.units_shares_authorized - record.units_shares_issued

    @api.depends('entity_id.entity_type')
    def _compute_ownership_par_value(self):
        for record in self:
            entity = record.entity_id

            if entity._is_corp():
                record.hide_ownership_par_value = False
                record.ownership_authorized_units_shares_required = True
            else:
                record.hide_ownership_par_value = True
                record.ownership_authorized_units_shares_required = False

    def _get_ownership_json_for_automation(self):
        ownership = {}
        for record in self:
            ownership['classOfUnits'] = record.name
            ownership['parValue'] = record.par_value
            ownership['series'] = record.series
            ownership['unitsSharesAuthorized']  = record.units_shares_authorized
            ownership['unitsSharesIssued'] = record.units_shares_issued
            ownership['owners'] = []
            for owner in record.ownership_ids:
                ownership['owners'].append({
                    'memberName': owner.owner_id.name,
                    'address': owner.owner_id._get_address_details(),
                    'dateIssued': owner.date_issued.strftime('%m/%d/%Y') if owner.date_issued else None,
                    'unitsSharesIssued': owner.units_shares_issued,
                    'status': owner.status,
                    'percentage': owner.percentage,
                    'ownerType': owner.owner_type,
                    'dateCanceled': owner.date_canceled.strftime('%m/%d/%Y') if owner.date_canceled else None,
                    'nationality': owner.nationality,
                    'taxId': owner.tax_id,
                    'notes': owner.notes
                })
        return ownership
