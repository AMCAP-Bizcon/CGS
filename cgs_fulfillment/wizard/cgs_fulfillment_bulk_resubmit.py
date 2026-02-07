from odoo import fields, models, api


class CgsFulfillmentBulkResubmit(models.TransientModel):
    _name = 'cgs.fulfillment.bulk.resubmit'
    _description = 'Bulk resubmit'

    def action_bulk_resubmit(self):
        fulfillment_statuses = ['waiting_for_state', 'ready_for_delivery', 'complete', 'cancelled']
        automation_statuses = ['in_progress', 'complete']
        current_user = self.env.user

        selected_workflows = self.env['cgs.fulfillment.workflow'].browse(self._context.get('active_ids', []))
        for workflow in selected_workflows:
            subtask = workflow._get_subtask()
            if subtask.status not in fulfillment_statuses and subtask.automation_status not in automation_statuses:
                subtask.action_resubmit()
                subtask.message_post(
                    body=f"User {current_user.name} triggered the automation for subtask ID: {subtask.id}"
                    )
            else:
                subtask.message_post(
                    body="Automation request was ignored because the filing has already been submitted. If this is a "
                         "mistake, the order can be resubmitted as a single resubmit. "
                )
