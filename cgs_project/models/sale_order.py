from odoo import models, fields, api


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    project_id = fields.Many2one('cgs.project', string='Project', required=False)

    @api.model
    def create(self, vals):
        order = super(SaleOrder, self).create(vals)
        # When a new order is created under a project update the project priority to same as that of the order
        if order.order_priority and order.project_id:
            order.project_id.priority = order.order_priority
        return order
    
    @api.depends("state", "order_line.fulfillment_status", "order_line.product_uom_qty")
    def _compute_external_status(self):
        #Capture Old Statuses (Before recalculation)
        old_statuses = {o.id: o.external_status for o in self}
        
        #Call Super
        super(SaleOrder, self)._compute_external_status()
        
        #Check for Transition to 'Complete'
        for order in self:
            old_status = old_statuses.get(order.id)
            new_status = order.external_status
            
            #If status changed AND is now Complete
            if new_status != old_status and new_status == 'Complete':
                try:
                    order._check_evidence_delivery_on_complete(old_status)
                except Exception as e:
                    error_msg = f"Order {order.name}: Failed to send evidence email: {e}"
                    _logger.exception(error_msg)
                    # Notify user via Chatter on the Order
                    order.message_post(body=error_msg)
    
    # ============================================================
    # GALAXY-3823: Evidence Email on Order Completion
    # ============================================================
    
    def _check_evidence_delivery_on_complete(self, old_status):
        """Check if evidence email should be sent when order completes.
        Called when order external_status transitions to 'Complete'.
        Respects project-level evidence delivery preferences.
        """
        self.ensure_one()

        project = self.project_id
        if not project:
            # No project - use default behavior (no automatic email)
            return

        # FEATURE FLAG: Check if evidence delivery is enabled
        # If disabled (0 or False), stop here.
        if not project._is_evidence_delivery_email_enable:
            return

        # Only trigger if this is a real transition to Complete (not already Complete)
        if old_status == 'Complete':
            return



        preference = project.evidence_delivery_preference

        # GALAXY-3825: Do not send if preference is set to 'do_not_send'
        if preference == 'do_not_send':
            _logger.info(f"Order {self.name}: Evidence email suppressed (do_not_send preference)")
            return

        # GALAXY-3823: Send at order completion
        if preference == 'at_order_completion':
            self._send_order_evidence_email()

        # at_project_completion: Don't send now, will be handled by project completion
        # at_line_item_completion: Handled elsewhere (existing manual flow)

    def _send_order_evidence_email(self):
        """Send consolidated evidence email for all completed line items in this order."""
        self.ensure_one()
        project = self.project_id
        if not project:
            _logger.warning(f"Order {self.name}: Cannot send evidence email - no project linked")
            return

        # 1. Collect Valid Workflows
        workflows = self.order_line.fulfillment_workflow_id.filtered(lambda fw: fw.status in ('ready_for_delivery', 'complete'))

        if not workflows:
            return

        # 2. Get Recipients (Specific to Order-level sending logic)
        to_emails = set()
        cc_emails = set()

        if project.evidence_email_to_ids:
            to_emails = set(project.evidence_email_to_ids.filtered(lambda p: p.email).mapped('email'))
        else:
            to_emails = set(self.partner_shipping_ids.filtered(lambda p: p.email).mapped('email'))

        if project.evidence_email_cc_ids:
            cc_emails = set(project.evidence_email_cc_ids.filtered(lambda p: p.email).mapped('email'))
        elif self.user_id and self.user_id.email:
            cc_emails = {self.user_id.email}

        if not to_emails:
            _logger.warning(f"Order {self.name}: No email recipients found for evidence email")
            return

        # 3. Call Reusable Logic
        # Pass 'self' as the origin_record so email is attached to the Order
        workflows.with_delay(
                description=f"Sending order evidence email for {self.name}",
                identity_key=f"{self._name}({self.id}).send_evidence_email",
            )._send_evidence_email_bridge(
                origin_record=self,
                to_emails=list(to_emails),
                cc_emails=list(cc_emails),
            )
