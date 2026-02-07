from odoo import fields, models


class CgsFulfillmentNoEvidence(models.TransientModel):
    _name = 'cgs.fulfillment.no.evidence'
    _description = 'Reason for not providing fulfillment evidence'

    no_evidence_reason = fields.Selection(required=True,
                                          selection=[('not_provided', 'Evidence not provided by jurisdiction'),
                                                     ('attached_to_related',
                                                      'Evidence attached to related service line')])

    fulfillment_workflow_id = fields.Integer(readonly=True)

    fulfillment_model = fields.Char(readonly=True)

    status = fields.Text(readonly=True)

    def update_reason(self):
        fulfillment_workflow = self.env[self.fulfillment_model].browse(self.fulfillment_workflow_id)
        fulfillment_workflow.update(
            {"no_evidence_reason": self.no_evidence_reason, "status": self.status})
        return {'type': 'ir.actions.act_window_close'}
