from odoo import models, fields, api
import logging
import io
import zipfile
_logger = logging.getLogger(__name__)


class CgsFulfillmentWorkflow(models.Model):
    _inherit = 'cgs.fulfillment.workflow'

    project_id = fields.Many2one('cgs.project', string='Project', related='order_id.project_id', store=True)
    
    # =========================================================
    def _send_evidence_email_bridge(self,origin_record, to_emails,cc_emails):
        """
        Background job entry point.
        Called asynchronously via with_delay().
        """
        project = self.project_id
        # Normalize emails (JSON-safe already, but be defensive)
        to_emails = to_emails or []
        cc_emails = cc_emails or []

        # Call synchronous logic
        self.process_evidence_email_batches(
            origin_record=origin_record,
            to_emails=to_emails,
            cc_emails=cc_emails,
            project=project
        )


    def _check_evidence_delivery_on_line_complete(self):
        """
        Trigger evidence email if Project Preference is 'At Line Item Completion'.
        Called automatically by _compute_evidence_trigger_status when status becomes 'complete'.
        """
        # 1. Check Project Preference
        project = self.project_id
        preference = project.evidence_delivery_preference

        if not project or preference != 'at_line_item_completion':
            return
        # FEATURE FLAG: Check if evidence delivery is enabled
        # If disabled (0 or False), stop here.
        if not project._is_evidence_delivery_email_enable:
            return

        # GALAXY-3825: Do not send if preference is set to 'do_not_send'
        if preference == 'do_not_send':
            _logger.info(f"Order {self.name}: Evidence email suppressed (do_not_send preference)")
            return

        # Validation: Must have Evidence
        # "Evidence emails must only be triggered for order lines that actually contain evidence."
        if not self.evidence_ids:
            _logger.warning(f"Workflow {self.item_number}: Skipping line-item evidence email - No evidence/reason provided.")
            return

        # 3. Get Recipients (Standard Logic: Project -> Order)
        to_emails = set()
        cc_emails = set()
        order = self.order_id

        if project.evidence_email_to_ids:
            to_emails = set(project.evidence_email_to_ids.filtered(lambda p: p.email).mapped('email'))
        else:
            to_emails = set(order.partner_shipping_ids.filtered(lambda p: p.email).mapped('email'))

        if project.evidence_email_cc_ids:
            cc_emails = set(project.evidence_email_cc_ids.filtered(lambda p: p.email).mapped('email'))
        elif order.user_id and order.user_id.email:
            cc_emails = {order.user_id.email}

        if not to_emails:
            _logger.warning(f"Workflow {self.item_number}: Skipping line-item evidence email - No recipients found.")
            return

        # 4. Process & Send
        # We pass 'order' as origin_record so the email subject refers to the Order, 
        # but we call the method on 'self' (single workflow) so the body ONLY contains this line item.
        #self.process_evidence_email_batches(order, to_emails, cc_emails, project)

        # 4. ASYNC JOBQUEUE CALL (JSON-SAFE)
        self.with_delay(
                description=f"Sending evidence email for {self.item_number}",
                identity_key=f"{self._name}({self.id}).send_evidence_email",
            )._send_evidence_email_bridge(
                origin_record=self,
                to_emails=list(to_emails),
                cc_emails=list(cc_emails),
            )
    
    def process_evidence_email_batches(self, origin_record, to_emails, cc_emails, project=None):
        """
        Main method to handle evidence emailing with size limits and batching.
        :param origin_record: The record triggering this (SaleOrder or CgsProject). Used for logging/attachment owner.
        :param to_emails: Set/List of email strings (To)
        :param cc_emails: Set/List of email strings (CC)
        :param project: The related project record (for configuration preferences)
        """
        if not self:
            _logger.info(f"No workflows to process for evidence email on {origin_record.name}")
            return

        # 1. Config Check
        max_size_mb = float(self.env['ir.config_parameter'].sudo().get_param('cgs.evidence_email_max_size_mb', 10))
        max_size_bytes = max_size_mb * 1024 * 1024

        # 2. Collect Attachments & Metadata
        all_attachment_data = []
        empty_workflows = []

        for workflow in self:
            has_attachment = False
            if workflow.evidence_ids:
                for evidence in workflow.evidence_ids:
                    if evidence.attachment_ids:
                        for attachment in evidence.attachment_ids:
                            has_attachment = True
                            size = attachment.file_size
                            if not size:
                                attachment._set_attachment_data(lambda a: a.raw or b'')
                                size = attachment.file_size
                            
                            all_attachment_data.append({
                                'workflow': workflow,
                                'attachment': attachment,
                                'size': size or 0,
                                'name': attachment.name
                            })
            
            if not has_attachment and workflow.no_evidence_reason:
                empty_workflows.append(workflow)

        # 3. Batching Logic
        batches = []
        current_batch = []
        current_batch_size = 0
        
        for item in all_attachment_data:
            if item['size'] > max_size_bytes:
                _logger.warning(f"Attachment {item['name']} ({item['size']} bytes) exceeds limit. Skipping.")
                # self.env['cgs.fulfillment.unit'].search([('parent_id', '=', item['workflow'].id),
                #     ('order_line_id','=',item['workflow'].order_line_id.id)]).message_post(body=f"Attachment '{item['name']}' was not included in the evidence email because its size exceeds the maximum allowed size of {max_size_mb} MB.")
                item['workflow']._get_subtask().message_post(body=f"Attachment '{item['name']}' was not included in the evidence email because its size exceeds the maximum allowed size of {max_size_mb} MB.")
                continue

            if current_batch_size + item['size'] > max_size_bytes:
                batches.append(current_batch)
                current_batch = []
                current_batch_size = 0
            
            current_batch.append(item)
            current_batch_size += item['size']
            
        if current_batch:
            batches.append(current_batch)

        if not batches and empty_workflows:
            batches.append([])

        total_parts = len(batches)
        attachment_format = project.evidence_attachment_format or 'individual' if project else 'individual'

        # 4. Process Batches
        for index, batch in enumerate(batches):
            part_num = index + 1
            batch_att_records = [x['attachment'] for x in batch]
            
            # Build Fulfillment Items Dict for Body
            batch_fulfillment_items = {}
            for x in batch:
                wf = x['workflow']
                if wf not in batch_fulfillment_items:
                    batch_fulfillment_items[wf] = []
                if x['name'] not in batch_fulfillment_items[wf]:
                    batch_fulfillment_items[wf].append(x['name'])
            
            # Add Empty Workflows (Only to Part 1)
            if part_num == 1:
                for wf in empty_workflows:
                    selection_values = wf._fields.get('no_evidence_reason').selection
                    if selection_values:
                        selected_value_tuple = next(
                            filter(lambda x: x[0] == wf.no_evidence_reason, selection_values), None)
                        if selected_value_tuple:
                            batch_fulfillment_items[wf] = [selected_value_tuple[1]]

            # Handle Zipping/Formatting
            final_attachment_ids = []
            if attachment_format == 'zip' and batch_att_records:
                zip_name = f"evidence_{origin_record.name}.zip"
                if total_parts > 1:
                    zip_name = f"evidence_{origin_record.name}_Part_{part_num}.zip"
                
                zip_attachment = self._create_evidence_zip(batch_att_records, zip_name, origin_record)
                final_attachment_ids = [zip_attachment.id]
            else:
                final_attachment_ids = [att.id for att in batch_att_records]

            # Suffix
            suffix = f" (Part {part_num}/{total_parts})" if total_parts > 1 else ""

            # Send
            self._send_evidence_email_batch(
                origin_record, to_emails, cc_emails, 
                batch_fulfillment_items, final_attachment_ids, suffix
            )

        _logger.info(f"Evidence emails for {origin_record.name} sent in {total_parts} parts")

    def _create_evidence_zip(self, attachments, zip_filename, origin_record):
        zip_buffer = io.BytesIO()
        seen_filenames = {}

        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
            for attachment in attachments:
                file_content = base64.b64decode(attachment.datas)
                filename = attachment.name
                if filename in seen_filenames:
                    seen_filenames[filename] += 1
                    name_parts = filename.rsplit('.', 1)
                    if len(name_parts) == 2:
                        filename = f"{name_parts[0]}_{seen_filenames[filename]}.{name_parts[1]}"
                    else:
                        filename = f"{filename}_{seen_filenames[filename]}"
                else:
                    seen_filenames[filename] = 0
                zip_file.writestr(filename, file_content)

        zip_buffer.seek(0)
        zip_data = base64.b64encode(zip_buffer.read())

        return self.env['ir.attachment'].create({
            'name': zip_filename,
            'type': 'binary',
            'datas': zip_data,
            'mimetype': 'application/zip',
            'res_model': origin_record._name, # Attach to Order or Project
            'res_id': origin_record.id,
        })

    def _send_evidence_email_batch(self, origin_record, to_emails, cc_emails, fulfillment_items, attachment_ids, subject_suffix=""):
        # Determine Context Variables based on Origin Record Type
        entity_name = ""
        company_name = ""
        
        # Safe handling for both Order and Project records
        if origin_record._name == 'sale.order':
            entity_name = origin_record.entity_id.name if origin_record.entity_id else ''
            company_name = origin_record.company_id.name
        elif origin_record._name == 'cgs.project':
            # For project, we might want to list "Various" or the Account name
            entity_name = origin_record.account_id.name or "Project Entities"
            company_name = origin_record.company_id.name

        ctx = {
            'entity_name': entity_name,
            'order_id': origin_record.name, # Template uses {{ order_id }} in subject/body
            'fulfillment_items': fulfillment_items,
            'email_to': ','.join(to_emails),
            'email_cc': ','.join(cc_emails) if cc_emails else '',
            'email_from': self.env.user.email,
            'from_display_name': self.env.user.display_name,
            'company_id': company_name
        }

        template = self.env.ref('cgs_fulfillment.email_template_fulfillment_email_evidence').with_context(ctx)

        email_values = {}
        if attachment_ids:
            email_values['attachment_ids'] = [(6, 0, attachment_ids)]
        
        if subject_suffix:
            render_res = template._render_field('subject', [origin_record.id], compute_lang=True)
            base_subject = render_res.get(origin_record.id, '')
            email_values['subject'] = f"{base_subject}{subject_suffix}"

        template.send_mail(origin_record.id, force_send=True, email_values=email_values if email_values else None)

        # Chatter Logging
        for workflow in fulfillment_items.keys():
            if workflow.first_evidence_attachment_file:
                workflow._get_subtask().message_post(
                    body=f"Evidence emailed to: {', '.join(to_emails)} {subject_suffix}"
                )
    
    def write(self, vals):
        # Capture records that are completing BEFORE the write (status change)
        # We need to know which specific records are transitioning to 'complete'
        completing_records = self.filtered(lambda r: r.status != 'complete') if vals.get('status') == 'complete' else self.env[self._name]

        # Call Super
        res = super(CgsFulfillmentWorkflow, self).write(vals)

        # 3. Trigger Evidence Logic if applicable
        if completing_records:
            for wf in completing_records:
                try:
                    wf._check_evidence_delivery_on_line_complete()
                except Exception as e:
                    error_msg = f"Workflow {wf.item_number}: Failed to trigger evidence email. Error: {str(e)}"
                    _logger.exception(error_msg)
                    # Notify user via Chatter
                    try:
                        subtask = wf._get_subtask()
                        if subtask and hasattr(subtask, 'message_post'):
                            subtask.message_post(body=error_msg)
                    except Exception as log_error:
                        _logger.error("Workflow %s: Failed to post error note to chatter: %s", wf.item_number, log_error)
        
        return res
