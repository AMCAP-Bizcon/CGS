from odoo import fields, models, exceptions


class CgsFulfillmentAssignment(models.TransientModel):
    _name = 'cgs.fulfillment.assignment'
    _description = 'Set Fulfillment Assignment'

    def _get_default_company(self):
        company = self.workflow_model.company_id
        if len(company) > 1:
            raise exceptions.ValidationError(
                "It is not possible to assign specialist to fulfillment from different companies."
            )
        return company.id

    specialist_id = fields.Many2one('res.users', string='Assign To', domain=lambda self: self.workflow_model._get_specialist_domain())
    company_id = fields.Many2one("res.company", default=_get_default_company)

    @property
    def workflow_model(self):
        return self.env['cgs.fulfillment.workflow'].browse(
            self._context.get('active_ids', [])
        )

    def update_assignments(self, batch_size=10):
        workflows = self.workflow_model
        processed_ids = self.env.context.get('processed_ids', [])
        pending_workflows = workflows.filtered(lambda item: item.id not in processed_ids)
        res = {'type': 'ir.actions.act_window_close'}
        if pending_workflows:
            pending_workflows[:batch_size].update({"specialist_id": self.specialist_id})
            processed_ids += pending_workflows[:batch_size].ids
            res['context'] = {
                'processed_ids': list(processed_ids),
                'execution_info': {
                    'unfinished': len(pending_workflows) > batch_size,
                    'progress': len(processed_ids)/len(workflows),
                    'progress_report': f"{len(processed_ids)}/{len(workflows)}",
                }
            }
        return res