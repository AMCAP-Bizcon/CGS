from odoo import models,fields,api


class CgsGemsIntegrationOrderResyncWizard(models.TransientModel):
    _name = 'cgs.gems.integration.order.resync.wizard'
    _description = 'GEMS Order Resync Wizard'

    message = fields.Char( required=True)
    show_action_send = fields.Boolean(required=True)

    @api.model
    def default_get(self, fields):
        res = super().default_get(fields)
        selected_orders = self.env['sale.order'].browse(
            self._context.get('active_ids', [])
        )
        audit_or_qoutes = selected_orders.filtered(lambda o: o.audit_config_id or o.state not in ['sale', 'done', 'cancel'] or not o.order_line.fulfillment_workflow_id)
        if audit_or_qoutes:
            message = "GEMS Order Resync is not available for Quotes and Audit Orders"
        else:
            orders_missing = selected_orders.filtered(lambda o: not o.entity_id.gems_entity_id)
            message = "Please confirm the selected orders should be sent to GEMS."
            if orders_missing:
                order_names = ', '.join(orders_missing.mapped('name'))
                message = f"The following orders do not have a Gems Entity ID and will be skipped:\n{order_names}"
        res.update(
            message=message,
            show_action_send = not audit_or_qoutes
        )
        return res

    def action_resync_with_gems(self):
        selected_orders = self.env['sale.order'].browse(
            self._context.get('active_ids', [])
        )
        orders = selected_orders.filtered(lambda o: o.entity_id.gems_entity_id)
        orders._handle_event(resync=True)

        workflows = orders.order_line.fulfillment_workflow_id
        workflows._handle_ar_event()

        workflows.evidence_ids._handle_event()

        supporting_document_ids = self.env['cgs.entity.supporting.document'].search([('fulfillment_workflow_id', 'in', workflows.ids)])
        supporting_document_ids._handle_event()
