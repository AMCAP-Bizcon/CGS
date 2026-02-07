from odoo import models, fields, api
from odoo.exceptions import ValidationError
from odoo.addons.cgs.const import NO_ORDER_LINES_WARNING_MSG, QUOTE_NEEDS_PAYMENT_MSG
from odoo.exceptions import UserError
from odoo.addons.cgs.const import PRODUCT_NAME_AR_FROM_SUBS, UCC_PRODUCTS_WITH_NO_FILING
import xlsxwriter
import json
import base64
import io
import logging

_logger = logging.getLogger(__name__)
# Map internal fulfillment status to values more relevant to external customers & partners
priority_by_status = {
    "waiting_for_client": 1,  # dictates entire order
    "ready": 2,
    "action_required": 4,
    "waiting_for_state": 4,
    "ready_for_delivery": 4,
    "complete": 5,
    "cancelled": 6,  # least significant; only if everything else is cancelled
}
default_label = "In Progress"
label_by_rank = {
    -1: "Cancelled",
    0: "Quotation",
    1: "Waiting for Client",
    2: "In Progress",
    4: "Waiting for State",
    5: "Complete",
    6: "Cancelled",
    7: default_label,
    100: "",
}


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    is_fulfillment_in_progress = fields.Boolean(compute='_compute_fulfillment_status')

    is_fulfilled = fields.Boolean(compute='_compute_fulfillment_status')

    fulfillment_statuses = fields.Char(compute='_compute_fulfillment_status', search='_filter_fulfillment_status')

    external_status = fields.Char(compute='_compute_external_status', store=True, string='Order Fulfillment Status')

    fulfillment_exceptions = fields.One2many('cgs.sale.order.fulfillment.exception.rel',
                                             compute='_compute_fulfillment_exceptions', store=False,
                                             readonly=True)

    fulfillment_status_updated_timestamp = fields.Datetime(compute='_compute_external_status',
                                                           store=True, string='Fulfillment Status Updated Timestamp')
    completion_timestamp = fields.Datetime(compute='_compute_external_status', store=True)

    is_seal_present = fields.Boolean(compute='_compute_seal_present', store=True)

    entity_previous_name = fields.Char(related='entity_id.previous_name')

    background_job_ids = fields.One2many(
        'cgs.background.jobs',
        'order_id',
        string="Background Job"
    )

    failed_record_count = fields.Integer(
        string="Failed Records Count",
        compute='_compute_failed_record_count'
    )

    @api.depends('background_job_ids.failed_record_ids')
    def _compute_failed_record_count(self):
        for order in self:
            order.failed_record_count = sum(len(job.failed_record_ids) for job in order.background_job_ids)

    @api.depends("order_line.fulfillment_status")
    def _compute_seal_present(self):
        for record in self:
            record.is_seal_present = False
            for line in record.order_line:
                if line.product_template_id._is_seal() and line.product_uom_qty != 0:
                    record.is_seal_present = True
                    break

    @api.depends("state", "order_line.fulfillment_status", "order_line.product_uom_qty")
    def _compute_external_status(self):
        for order in self:
            # These order level status control the external status, otherwise line items must be considered
            best_rank = 100
            latest_updated_ts = False
            if order.state == "cancel":
                best_rank = -1
            elif order.state in ("draft", "sent"):
                best_rank = 0
            # Collect statuses for lines with positive quantity
            for line in order.order_line:
                if not line.fulfillment_workflow_id:
                    continue
                line_ts = line.fulfillment_workflow_id.status_updated_timestamp
                if line_ts and (not latest_updated_ts or line_ts > latest_updated_ts):
                    latest_updated_ts = line_ts
                if best_rank > 1 and line.fulfillment_status:
                    best_rank = min(
                        best_rank, priority_by_status.get(line.fulfillment_status, 7)
                    )
            if order.fulfillment_status_updated_timestamp != latest_updated_ts:
                order.fulfillment_status_updated_timestamp = latest_updated_ts
            external_status = label_by_rank.get(best_rank, default_label)
            if order.external_status != external_status:
                order.external_status = external_status
                order.completion_timestamp = order.fulfillment_status_updated_timestamp
                if external_status == "Complete":
                    # Get the updated billing method from the account,
                    # this would allow the Billing in Arrears process to work smoothly.
                    order._compute_billing_method()


    def _filter_fulfillment_status(self, operator, value):
        if operator not in ('=', '!='):
            return []
        if operator == '!=':
            operator = '<>'
        # This filter is constructed using a raw query to ensure better performance.
        self.env.cr.execute(
            f"""
            SELECT DISTINCT order_id
            FROM sale_order_line
            WHERE fulfillment_status {operator} %s AND company_id in %s
        """,
            (value, tuple(self.env.context.get('allowed_company_ids', self.env.company.ids))),
        )
        order_ids = [row[0] for row in self.env.cr.fetchall()]
        return [('id', 'in', order_ids)]

    def _compute_fulfillment_status(self):
        for order in self:
            order_fulfillment_status = []
            if order.state == 'sale':
                is_fulfillment_in_progress = True
                for line in order.order_line:
                    if line.fulfillment_workflow_id:
                        if line.fulfillment_workflow_id.status not in order_fulfillment_status:
                            order_fulfillment_status.append(line.fulfillment_workflow_id.status)
                        if line.fulfillment_workflow_id._is_in_progress():
                            is_fulfillment_in_progress = is_fulfillment_in_progress & True
                        else:
                            is_fulfillment_in_progress = False
                order.is_fulfillment_in_progress = is_fulfillment_in_progress
            else:
                order.is_fulfilled = False
                order.is_fulfillment_in_progress = False
            order.is_fulfilled = order.external_status == 'Complete'
            order.fulfillment_statuses = ','.join(order_fulfillment_status)

    def _compute_fulfillment_exceptions(self):
        for order in self:
            order.fulfillment_exceptions = order.env['cgs.sale.order.fulfillment.exception.rel'].search(
                [('order_id', '=', order.id)])

    def action_fulfillment(self):
        return {
            'name': 'Fulfillment',
            'view_mode': 'tree,form',
            'type': 'ir.actions.act_window',
            'res_model': 'cgs.fulfillment.workflow',
            'domain': [('order_id', '=', self.id)],
            'context': self._context
        }

    def action_quotation_send(self):
        if len(self.order_line) > 0:
            res = super(SaleOrder, self).action_quotation_send()
        else:
            raise ValidationError(NO_ORDER_LINES_WARNING_MSG)
        return res

    def action_set_to_order(self):
        if self.check_payment():
            context = self._context.copy()
            # Update context so that entity information modal displays when quote is converted to an order
            context['get_entity_info'] = True
            return self.with_context(context).action_confirm()
        else:
            raise ValidationError(QUOTE_NEEDS_PAYMENT_MSG)

    def action_confirm(self, order_source=None):
        if len(self.order_line) > 0:

            if self.entity_id and not self.entity_id.domestic_jurisdiction_id:
                self.entity_id._compute_domestic_jurisdiction()

            formation_jurisdiction_id = self._create_entity_data()
            if self._context.get('get_entity_info'):
                # super action_confirm method will be call by save from entity information dialog if part of this action
                result = self._get_detail_view(True, formation_jurisdiction_id)
            else:
                result = self._complete_confirm(order_source)

        else:
            raise ValidationError(NO_ORDER_LINES_WARNING_MSG)
        return result

    def _complete_confirm(self, order_source=None):
        result = super(SaleOrder, self).action_confirm()
        self.entity_id._populate_email()
        if self.entity_id._is_new():
            self.entity_id._set_pending()
        self._create_fulfillment_tasks()
        self._send_ar_from_subs_order_notification()
        return result

    def action_cancel(self):
        entity = self.entity_id

        cancel_my_order = True
        order_id = self.id
        fulfillment_work_flow_objects = self.env['cgs.fulfillment.workflow'].search([('order_id', '=', order_id)])

        for obj in fulfillment_work_flow_objects:
            automation_status = obj.automation_status
            status = obj.status
            is_ucc_product_with_no_automation = obj.product_template_id.name in UCC_PRODUCTS_WITH_NO_FILING
            if status in ("complete", "ready_for_delivery"):
                cancel_my_order = False
                break
            else:
                if automation_status in ("in_progress", "complete") and not is_ucc_product_with_no_automation:
                    cancel_my_order = False
                    break

        if cancel_my_order:
            # update entity status to cancelled only if entity is in pending pr mewe status
            if entity._is_pending() or entity._is_new():
                entity._set_cancelled()

            for line in self.order_line:
                line._cancel()

            response = super(SaleOrder, self).action_cancel()

            if len(fulfillment_work_flow_objects):
                fulfillment_work_flow_objects[0].send_notification_to_partner(event='order-line-cancelled')
            return response
        else:
            raise UserError("This order cannot be cancelled")

    def _create_entity_data(self):
        formation_jurisdiction_id = None

        for line in self.order_line:
            if line.product_template_id.is_formation():
                formation_jurisdiction_id = line._get_juridsiction()
                self.entity_id.domestic_jurisdiction_id = formation_jurisdiction_id
            line._create_entity_data()

        return formation_jurisdiction_id

    def _get_subscription_start_date_from_order(self):

        # If the order is defined with a specific start date it will apply to all line items that are subscriptions
        if self.subscription_start_type == 'specific_date':
            return self.subscription_start_date
        else:
            return None

    def _create_fulfillment_tasks(self):
        for line in self.order_line:
            if line.display_type != 'line_section' and not line.fulfillment_workflow_id and \
                    line.product_template_id.fulfillment_model != 'none':
                line._create_fulfillment()

    def _clone_order(self):
        # This function is not used currently but might be needed in the near future for the new AARS workflow
        # TODO: Fix the slowness in the quote creation.
        order_values = {
            'partner_id': self.partner_invoice_ids[0].id,
            'ordered_for_id': self.ordered_for_id.id,
            'partner_invoice_ids': self.partner_invoice_ids,
            'partner_shipping_ids': self.partner_shipping_ids,
            'partner_shipping_cc_ids': self.partner_shipping_cc_ids,
            'entity_id': self.entity_id.id,
            'subscription_start_type': "jurisdiction_default",
            'subscription_start_date': False,
            'subscription_end_type': "anniversary",
            'subscription_end_date': False,
            'order_line': [],
            'company_id': self.company_id.id,
            'user_id': self.user_id.id,
            'partner_webhook_url': self.partner_webhook_url,
            'matter_number': self.matter_number
        }
        order = self.create(order_values)
        entity_id = self.entity_id
        line = order._create_order_line(self.env.get_record_name_by_xml_id(PRODUCT_NAME_AR_FROM_SUBS), entity_id, entity_id.domestic_jurisdiction_id)
        line._onchange_costs()
        entity = self.entity_id
        # Clone Governance data
        for governance_id in self.governance_ids:
            self.env['cgs.entity.governance'].create({
                'partner_id': governance_id.partner_id.id,
                'order_id': order.id,
                'company_id': order.company_id.id,
                'entity_id': entity.id,
                'appointment_type': governance_id.appointment_type
            })
        # Clone filing info data
        existing_filing_info_id = self.filing_info_id
        filing_info_id = order.filing_info_id
        filing_info_id.alternative_name = existing_filing_info_id.alternative_name
        filing_info_id.veteran_owned = existing_filing_info_id.veteran_owned
        filing_info_id.llc_members = existing_filing_info_id.llc_members
        filing_info_id.naics_code = existing_filing_info_id.naics_code
        filing_info_id.responsible_party = existing_filing_info_id.responsible_party

    def _is_completed_ar_opt_in_order(self):
        is_ar_opt_in_line_present = False
        for order_line in self.order_line:
            if order_line.display_type != 'line_section' and order_line.fulfillment_status == 'complete'\
                    and order_line.product_template_id._is_ar_opt_in():
                is_ar_opt_in_line_present = True
                break
        return is_ar_opt_in_line_present

    def _send_ar_from_subs_order_notification(self):
        is_ar_from_subs_order = True
        fulfillment = None
        for order_line in self.order_line:
            if order_line.display_type != 'line_section':
                if order_line.product_template_id._is_ar_from_subs():
                    fulfillment = order_line.fulfillment_workflow_id
                else:
                    is_ar_from_subs_order = False
                    break

        if self._context.get('bypass_external_integrations') is not True and not self.env.context.get("handle_action_required"):
            if is_ar_from_subs_order and fulfillment and fulfillment.status != 'action_required':
                fulfillment.send_notification_to_partner(event='order-confirmed')

    def action_export_failed_records(self):
        self.ensure_one()
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        worksheet = workbook.add_worksheet("Failed Records")

        headers = []
        rows = []

        for record in self.background_job_ids.failed_record_ids:
            try:
                parsed = json.loads(record.record)
            except Exception:
                parsed = {}

            for key in parsed.keys():
                if key not in headers:
                    headers.append(key)

            rows.append((parsed, record.exception_reason or ''))

        headers.append('Exception Reason')

        for col, header in enumerate(headers):
            worksheet.write(0, col, header)

        for row_idx, (parsed, exception) in enumerate(rows, start=1):
            for col_idx, header in enumerate(headers):
                value = parsed.get(header, '') if header != 'Exception Reason' else exception
                worksheet.write(row_idx, col_idx, str(value))

        workbook.close()
        output.seek(0)
        file_data = base64.b64encode(output.read())
        output.close()

        attachment = self.env['ir.attachment'].create({
            'name': f'Failed_Records_{self.name}.xlsx',
            'type': 'binary',
            'datas': file_data,
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'self'
        }
    
 

    def write(self, vals):
        new_status = vals.get('payment_status')
        #payment status is forced
        if new_status in ['paid', 'in_payment']:
            orders_to_monitor = self.filtered(lambda order: order.state not in ['draft', 'cancel'] and order.payment_status not in ['paid', 'in_payment'])
            if orders_to_monitor:
                orders_to_monitor._process_ar_payment_fulfillment_transition(new_status)
        return super().write(vals)

    def _compute_payment_status(self):
        """
        Override to detect when payment status changes to 'paid'.
        """
        # Capture Old Status
        old_statuses = {order.id: order.payment_status for order in self}

        # Call Super
        super(SaleOrder, self)._compute_payment_status()

        # Check for Changes
        for order in self:
            old_status = old_statuses.get(order.id)
            if order.state in ['draft', 'cancel'] or  old_status in ['paid', 'in_payment']:
                continue
            new_status = order.payment_status

            # Trigger only if it CHANGED to 'paid' or 'in_payment'
            if new_status in ['paid', 'in_payment']:
                order._process_ar_payment_fulfillment_transition(new_status, old_status)

    def _process_ar_payment_fulfillment_transition(self, new_payment_status, old_payment_status=None):
        """
        Automatically transition AR fulfillment workflows from Action Required to Ready.
        """
        payment_req_reason = self.env.ref('cgs_fulfillment.AR_reason_payment_req', raise_if_not_found=False)
        
        if not payment_req_reason:
            _logger.error("Auto-Fulfillment Error: 'AR_reason_payment_req' data not found. Cannot transition workflows.")
            return

        #Filter all workflows in one go
        workflows = self.order_line.fulfillment_workflow_id.filtered(
            lambda fw: fw.product_template_id.is_ar_filing 
            and fw.status == 'action_required' 
            and fw.action_required_reason_id == payment_req_reason
        )
        if not workflows:
            return

        
        # 3. Write to all records at once (Batch Write)
        workflows.write({
            'status': 'ready',
            'action_required_reason_id': False
        })

        # 4. Loop for Logging
        for workflow in workflows:
            old_payment_status = old_payment_status or workflow.order_id.payment_status
            # 6. Create Log Note
            body = (
                "<ul>"
                f"<li>Order Payment Status: {old_payment_status} &#8594; {new_payment_status}</li>"
                "</ul>"
            )

            # 7. Post Message to SUBTASK (The Fulfillment Details Screen)
            # We access the subtask (e.g., the Annual Report record) which supports chatter
            try:
                subtask = workflow._get_subtask()
                if subtask and hasattr(subtask, 'message_post'):
                    subtask.message_post(body=body)
                else:
                    # Fallback: Post to the Order if subtask doesn't support it
                    self.message_post(body=body)
            except Exception as log_err:
                # Log error internally but DO NOT fail the transaction
                _logger.warning(f"Could not post log note for workflow {workflow.id}: {log_err}")