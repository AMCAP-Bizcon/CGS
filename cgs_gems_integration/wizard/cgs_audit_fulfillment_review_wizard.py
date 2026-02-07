from odoo import fields, models, api


class CgsAuditFulfillmentReviewWizard(models.TransientModel):
    _inherit = 'cgs.audit.fulfillment.review.wizard'

    audit_gems_entity_id = fields.Char(related="fulfillment_id.audit_gems_entity_id", string="GEMS Entity ID")

    gems_entity_id = fields.Char(string="GEMS Entity ID")

    @api.onchange('fulfillment_id')
    def _onchange_fulfillment_id(self):
        super(CgsAuditFulfillmentReviewWizard, self)._onchange_fulfillment_id()
        self.gems_entity_id = self.matched_entity_id.gems_entity_id if self.matched_entity_id else self.audit_gems_entity_id

    def update_entity_and_review(self):
        super(CgsAuditFulfillmentReviewWizard, self).update_entity_and_review()
        if self.matched_entity_id:
            self.matched_entity_id.gems_entity_id = self.gems_entity_id
