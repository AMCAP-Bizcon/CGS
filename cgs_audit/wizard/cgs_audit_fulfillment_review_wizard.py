from odoo import fields, models, api, Command
from odoo.addons.cgs.const import ENTITY_UNIT_STATUSES


class CgsAuditFulfillmentReviewWizard(models.TransientModel):
    _name = 'cgs.audit.fulfillment.review.wizard'
    _description = 'CGS Audit Fulfillment Review Wizard'

    fulfillment_id = fields.Many2one("cgs.fulfillment.audit")

    # Audit results fields
    account_id = fields.Many2one('res.partner', related='fulfillment_id.account_id', string='Account')
    audit_entity_name = fields.Char(related="fulfillment_id.entity_name", string="Audited Entity Name")
    audit_filing_type = fields.Selection(related="fulfillment_id.filing_type")
    audit_entity_type = fields.Selection(related="fulfillment_id.entity_type")
    audit_forced_name = fields.Char(related="fulfillment_id.audit_forced_name", string="Forced Name")
    audit_filing_date = fields.Date(related="fulfillment_id.filing_date", string="Date of Formation")
    audit_qualification_date = fields.Date(related="fulfillment_id.qualification_date", string="Date of Qualification")
    audit_state_file_number = fields.Char(related="fulfillment_id.state_file_number")
    audit_entity_status = fields.Selection(related="fulfillment_id.state_status")

    matched_unit_id = fields.Many2one("cgs.entity.unit")
    matched_entity_id = fields.Many2one("cgs.entity")

    # Existing Information fields
    entity_account_id = fields.Many2one(related='matched_entity_id.account_id', string='Account')
    entity_name = fields.Char(string="Entity Name")
    filing_type = fields.Selection([('domestic', 'Domestic'), ('foreign', 'Foreign')])
    entity_type = fields.Selection(selection='_get_type_values')
    forced_name = fields.Char(string="Forced Name")
    filing_date = fields.Date(string="Date of Formation")
    qualification_date = fields.Date(string="Date of Qualification")
    state_file_number = fields.Char()
    status = fields.Selection(selection=ENTITY_UNIT_STATUSES)

    cross_account_unit_ids = fields.Many2many("cgs.entity.unit", compute='_compute_cross_account_unit_ids')

    def _get_type_values(self):
        entity_model = self.env['cgs.entity']
        return entity_model._get_type_values()

    @api.depends('fulfillment_id')
    def _compute_cross_account_unit_ids(self):
        for record in self:
            record.cross_account_unit_ids = record.fulfillment_id._get_cross_account_units()


    @api.onchange('fulfillment_id')
    def _onchange_fulfillment_id(self):
        self.matched_entity_id = self.fulfillment_id._get_entity()
        self.matched_unit_id = self.fulfillment_id._get_entity_unit(self.matched_entity_id)
        self.entity_name = self.matched_entity_id.name if self.matched_entity_id else self.audit_entity_name
        self.filing_type = self.matched_unit_id.filing_type if self.matched_unit_id else self.audit_filing_type
        self.entity_type = self.matched_entity_id.entity_type if self.matched_entity_id else self.audit_entity_type
        self.forced_name = self.matched_unit_id.forced_name if self.matched_unit_id else self.audit_forced_name
        self.filing_date = self.matched_unit_id.registration_date if self.matched_unit_id else self.audit_filing_date
        self.qualification_date = self.matched_unit_id.registration_date if self.matched_unit_id else self.audit_qualification_date
        self.state_file_number = self.matched_unit_id.state_file_number if self.matched_unit_id else self.audit_state_file_number
        self.status = self.matched_entity_id.status if self.matched_entity_id else self.audit_entity_status

    def update_entity_and_review(self):
        if self.matched_entity_id:
            self.matched_entity_id.write({
                'name': self.entity_name,
                'entity_type': self.entity_type,
            })
        if not (self.matched_entity_id or self.matched_unit_id):
            # Entity and unit will be created in the post audit quote generate job
            self.fulfillment_id.write({'account_manager_reviewed': True})
            return

        self.matched_unit_id.write({
            'forced_name': self.forced_name,
            'state_file_number': self.state_file_number,
            'registration_date': self.filing_date if self.filing_type == 'domestic' else self.qualification_date,
            'filing_type': self.filing_type,
        })
        self.fulfillment_id.write({
            'entity_unit_id': self.matched_unit_id.id,
            'account_manager_reviewed': True
        })
