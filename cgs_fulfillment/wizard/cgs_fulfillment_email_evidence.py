from odoo import fields, models
from odoo.exceptions import ValidationError


class CgsFulfillmentEmailEvidence(models.TransientModel):
    _name = 'cgs.fulfillment.email.evidence'
    _description = 'Email Evidence'

    # Get evidence from each workflow.
    # Get order for each workflow.
    # Combine all evidence by order.
    # Email to contact on order.
    # Handle successes and failures separately.

    def email_evidence(self):

        # Get all the 'checked' workflows
        fulfillment_workflows = self.env['cgs.fulfillment.workflow'].browse(
            self._context.get('active_ids', [])
        )

        order_id_workflow_dict = {}
        order_id_email_dict = {}
        order_id_cc_email_dict = {}  

        workflows_missing_email_address = []
        workflows_not_ready_for_delivery = []

        for workflow in fulfillment_workflows:

            # Only allowed to email 'ready for delivery' or 'complete' items.
            if workflow.status not in ['ready_for_delivery', 'complete']:
                workflows_not_ready_for_delivery.append(workflow.item_number)
                print(f"Workflow not ready for delivery: {workflow.item_number}")

            order = workflow.order_id

            # Add all delivery email addresses to an array for each order and store in a dict of order:[emails]
            for partner_shipping_id in order.partner_shipping_ids:
                if partner_shipping_id.email:
                    if order not in order_id_email_dict:
                        order_id_email_dict[order] = set()
                    order_id_email_dict[order].add(partner_shipping_id.email)
                else:
                    workflows_missing_email_address.append(workflow.item_number)
                    print(f"No email addresses exist for item / order: {workflow.item_number} / {order.name}")

            for partner_shipping_cc_id in order.partner_shipping_cc_ids:
                if partner_shipping_cc_id.email:
                    if order not in order_id_cc_email_dict:
                        order_id_cc_email_dict[order] = set()
                    order_id_cc_email_dict[order].add(partner_shipping_cc_id.email)

            # Add all workflows to an array for each order and store in dict of order:[workflow]
            if order not in order_id_workflow_dict:
                order_id_workflow_dict[order] = []
            order_id_workflow_dict[order].append(workflow)

        if workflows_not_ready_for_delivery:
            raise ValidationError(
                f"The following workflows are not marked as 'Ready For Delivery': {workflows_not_ready_for_delivery}")

        if workflows_missing_email_address:
            raise ValidationError(f"Unable to send emails for the following fulfillment items"
                                  f" due to missing email address for delivery contact: {workflows_missing_email_address}")

        # Emailing and database updates are separate processes.
        # Send all the emails first. Gather the orders that succeeded and update the fulfillment items.
        successful_orders = []
        failed_orders = []

        for order_id in order_id_email_dict.keys():
            try:
                email_addresses = order_id_email_dict[order_id]

                # Create an array of attachments to attach to the email template.
                # Create a dict of workflow:[attachment_names] to display on email.
                # If there's no evidence on a workflow, put the 'no evidence reason' in the array in the dict.
                attachments = []
                fulfillment_items = {}

                if order_id_workflow_dict.get(order_id):
                    for workflow in order_id_workflow_dict[order_id]:
                        fulfillment_items[workflow] = []
                        if workflow.evidence_ids:
                            for evidence in workflow.evidence_ids:
                                if evidence.attachment_ids:
                                    for attachment in evidence.attachment_ids:
                                        attachments.append(attachment.id)
                                        fulfillment_items[workflow].append(attachment.name)
                        # If there's no evidence then use the 'no evidence reason'
                        if not fulfillment_items[workflow]:
                            selection_values = workflow._fields.get('no_evidence_reason').selection
                            selected_value_tuple = next(
                                filter(lambda x: x[0] == workflow.no_evidence_reason, selection_values),
                                None)  # ('not_provided', 'Evidence not provided by jurisdiction')
                            if selected_value_tuple:
                                fulfillment_items[workflow].append(selected_value_tuple[1])

                cc_emails = set()

                # Existing CC (salesperson)
                if order_id.user_id.email:
                    cc_emails.add(order_id.user_id.email)

                # Shipping CC contacts
                if order_id in order_id_cc_email_dict:
                    cc_emails.update(order_id_cc_email_dict[order_id])

                ctx = {
                    'entity_name': order_id.entity_id.name,
                    'order_id': order_id.name,
                    'fulfillment_items': fulfillment_items,
                    'email_to': ','.join([email for email in email_addresses]),
                    'email_cc': ','.join(cc_emails),
                    'email_from': self.env.user.email,
                    'from_display_name': self.env.user.display_name,
                    'company_id': order_id.company_id.name
                }

                template = self.env.ref('cgs_fulfillment.email_template_fulfillment_email_evidence')

                if attachments:
                    template.attachment_ids = attachments
                else:
                    # For some reason, attachments seem to be getting cached from previous emails. Not sure if this is only a local issue.
                    template.attachment_ids = None

                template.with_context(ctx).send_mail(self.id, force_send=True)

                successful_orders.append(order_id)

            except:
                failed_orders.append(order_id)
                print(f"Failed sending email for order: {order_id}")

        # Save the ones that succeeded, handle the ones that failed below.
        for order_id in successful_orders:
            for workflow in order_id_workflow_dict[order_id]:
                workflow.update({'status': 'complete'})

                # if the workflow contains evidence, log chatter message indicating evidence was emailed
                if workflow.first_evidence_attachment_file:
                    workflow._get_subtask().message_post(body="Evidence emailed to: " + ', '.join(email_addresses))

        # If some items threw errors, show the item numbers on the frontend.
        if failed_orders:
            failed_workflows = []
            for order_id in failed_orders:
                workflows = order_id_workflow_dict[order_id];
                failed_workflows += [workflow.item_number for workflow in workflows]

            return {
                'name': 'Message',
                'type': 'ir.actions.act_window',
                'view_mode': 'form',
                'res_model': 'cgs.fulfillment.email.evidence.warning',
                'target': 'new',
                'context': {
                    'default_name': f"Email delivery failed for the following fulfillment items: {failed_workflows}"}
            }

        else:
            return {'type': 'ir.actions.act_window_close'}


class WarningPopupMessage(models.TransientModel):
    _name = 'cgs.fulfillment.email.evidence.warning'

    name = fields.Char('Message')
