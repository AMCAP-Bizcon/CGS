from odoo import fields, models, api
import logging

_logger = logging.getLogger(__name__)

class CgsFulfillmentStatus(models.TransientModel):
    _name = 'cgs.fulfillment.status'
    _description = 'Set Fulfillment Status'

    status = fields.Selection(selection=[
        #  the commented statuses below are not needed for first release but will likely be needed later
        # ('waiting_for_audit', 'Waiting for Audit'),
        # ('waiting_for_am', 'Waiting for AM'),
        ('ready', 'Ready'),
        ('waiting_for_client', 'Waiting for Client'),
        # ('client_pause', 'Client Pause'),
        ('cancelled', 'Cancelled'),
        # ('in_progress', 'In Progress'),
        ('waiting_for_state', 'Waiting for State'),
        ('ready_for_delivery', 'Ready for Delivery'),
        ('complete', 'Complete')], string='Fulfillment Status', required=True)

    validation_message = fields.Char(readonly=True)

    invalid_workflow_ids = fields.Many2many(comodel_name='cgs.fulfillment.workflow',
                                            relation='cgs_fulfillment_status_wizard_workflow_rel', readonly=True)

    is_admin = fields.Boolean(compute='_compute_is_admin', readonly = False)

    force_update = fields.Boolean(default=False)
    @api.depends('force_update')
    def _compute_is_admin(self):
        self.is_admin = False
        if self.env.user.has_group('base.group_system'):
            self.is_admin = True

    def action_update_statuses(self):

        selected_workflows = self.env['cgs.fulfillment.workflow'].browse(
            self._context.get('active_ids', [])
        )

        validation_error = False
        for workflow in selected_workflows:
            if self.status in ['ready_for_delivery', 'complete']:
                if self.force_update:
                    validation_error = False
                else:
                    if workflow.order_line_id.product_template_id.is_formation() and workflow._formation_validation():
                        validation_error = True
                    if workflow.order_line_id.product_template_id._is_ein() and workflow._ein_validation():
                        validation_error = True
                    if workflow.order_line_id.product_template_id._is_coa() and workflow._coa_validation():
                        validation_error = True
                    if workflow.order_line_id.product_template_id._is_ir() and workflow._ir_validation():
                        validation_error = True
                    if workflow.order_line_id.product_template_id._is_scorp() and workflow._scorp_validation():
                        validation_error = True
                    if workflow.order_line_id.product_template_id._is_ar_one_time() and workflow._ar_one_time_validation():
                        validation_error = True
                    if workflow.order_line_id.product_template_id._is_ar_subscription_with_filing() and workflow._ar_subscription_validation():
                        validation_error = True
            elif self.status == 'waiting_for_client' and not self.force_update:
                if not workflow._get_subtask().exception_reason_id:
                    validation_error = True
            if self.status == 'complete' and workflow.filer_needed and not workflow.filer_id:
                validation_error = True

            if not validation_error:
                workflow.update({"status": self.status})
                workflow._get_subtask()._webhook_conditions(workflow.status, workflow, workflow.automation_status)
                if self.status in ['ready_for_delivery', 'complete']:
                    workflow._change_entity_status()
                if self.status != 'waiting_for_state':
                    workflow.is_ribbon = False
                if self.status == 'cancelled':
                    # in previous revisions of this file, the cancel notification event was invoked directly from here
                    # however when a fix was put in place to update the line item qt
                    workflow._get_subtask()._status_cancel()
                # if status is changing to any other status than waiting for client, then consider the exception resolved
                if self.status != 'waiting_for_client':
                    subtask = workflow._get_subtask()
                    subtask.clear_exception_fields()
            validation_error = False

        return {'type': 'ir.actions.act_window_close'}
