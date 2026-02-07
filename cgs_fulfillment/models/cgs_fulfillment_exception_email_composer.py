import re
from odoo import fields, models, api
from odoo.exceptions import ValidationError
from odoo.addons.mail.wizard.mail_compose_message import MailComposer


class CgsFulfillmentMailComposer(models.TransientModel):
    _name = 'cgs.fulfillment.mail.compose.message'
    _inherit = ['mail.compose.message']
    _description = 'Email Exception Mail Composer'

    # these fields need to be redefined with unique table names to avoid conflicts with mail.compose.message fields
    attachment_ids = fields.Many2many(
        'ir.attachment', 'cgs_fulfillment_mail_compose_message_ir_attachments_rel',
        'wizard_id', 'attachment_id', 'Attachments')

    partner_ids = fields.Many2many(
        'res.partner', 'cgs_fulfillment_mail_compose_message_res_partner_rel',
        'wizard_id', 'partner_id', 'Additional Contacts',
        domain=[('type', '!=', 'private')])
    exception_reason_id = fields.Many2one('cgs.fulfillment.exception.reason',
                                          default=lambda self: self._get_default_exception_reason(),
                                          string='Exception Reason')

    exception_description = fields.Text(string='Exception Message',
                                        default=lambda self: self._get_default_exception_description())
    cta_url = fields.Text(string='Payment URL')
    cta_url_required = fields.Boolean(related='exception_reason_id.required_url')

    def _get_default_exception_reason(self):
        fulfillment = self.env[self._context.get('default_model')].browse(self._context.get('active_ids'))
        exceptions = self.env['cgs.sale.order.fulfillment.exception.rel'].search([
            ('fulfillment_id', '=', fulfillment.id),
        ], order='create_date desc')
        for exception in exceptions:
            if not exception.resolved_date:
                return exception.reason_id.id

    def _get_default_exception_description(self):
        fulfillment = self.env[self._context.get('default_model')].browse(self._context.get('active_ids'))
        exceptions = self.env['cgs.sale.order.fulfillment.exception.rel'].search([
            ('fulfillment_id', '=', fulfillment.id),
        ], order='create_date desc')
        for exception in exceptions:
            if not exception.resolved_date:
                return exception.description

    @api.onchange('exception_reason_id')
    def _onchange_exception_reason_id(self):
        if self.exception_reason_id:
            self.body = re.sub('<span id="EXCEPTION_REASON">(.*?)</span>', f'<span id="EXCEPTION_REASON">{self.exception_reason_id.email_text}</span>', self.body)
        if self.exception_reason_id.required_url:
            self.body = re.sub('<a class="btn btn-primary cta" href="(.*?)">', f'<a class="btn btn-primary cta" href="{self.cta_url}">', self.body)
        else:
            self.body = re.sub('<a class="btn btn-primary cta" href="(.*?)">', '<a class="btn btn-primary cta" href="#">', self.body)

    @api.onchange('cta_url')
    def _onchange_cta_url(self):
        if self.cta_url:
            self.body = re.sub('<a class="btn btn-primary cta" href="(.*?)">', f'<a class="btn btn-primary cta" href="{self.cta_url}">', self.body)

    def action_send_mail(self):
        # don't allow sending with PLACEHOLDER text still in the message
        if 'PLACEHOLDER' in self.body:
            raise ValidationError('Please replace all PLACEHOLDER\'s in the email before sending.')
            # return
        ret_val = None
        template = self.env['mail.template'].search([('id', '=', self.env.context.get('default_template_id'))])
        if template.name == 'Expected By Date Update':
            ret_val = super(CgsFulfillmentMailComposer, self).action_send_mail()
        else:
            # set automation status to manual and status to waiting for client
            if self.cta_url:
                self._onchange_cta_url()
            fulfillment = self.env[self._context.get('default_model')].browse(self._context.get('active_ids'))
            exceptions = self.env['cgs.sale.order.fulfillment.exception.rel'].search([
                ('fulfillment_id', '=', fulfillment.id)], order='create_date desc')
            last_exception = len(exceptions) and exceptions[0]
            exception = self.env['cgs.sale.order.fulfillment.exception.rel'].create({
                'reason_id': self.exception_reason_id.id,
                'description': self.exception_description,
                'order_id': fulfillment.order_id.id,
                'fulfillment_id': fulfillment.id,
                'workflow_id': fulfillment.parent_id.id,
                'exception_date': fields.Datetime.now(),
                'exception_type': 'exception_email'
            })

            workflow = self.env['cgs.fulfillment.workflow'].browse(fulfillment.parent_id.id)
            workflow_unit = workflow._get_subtask()

            if workflow.automation_status != 'none':
                workflow.write({'automation_status': 'error'})
            if workflow.status != 'waiting_for_client':
                workflow.write({'status': 'waiting_for_client'})
            # Remove whitespaces
            match = re.search('<span id="EXCEPTION_REASON">(.*?)</span>', self.body)

            if match:
                text_inside_span = match.group(1)
                cleaned_text = text_inside_span.replace('&nbsp;', '')
                # strip off placeholder span tag, but keep the text inside the tag
                self.body = re.sub('<span id="EXCEPTION_REASON">(.*?)</span>', cleaned_text, self.body)

            workflow.is_exception_resolved = False
            ret_val = super(CgsFulfillmentMailComposer, self).action_send_mail()
            if not last_exception or last_exception.resolved_date or last_exception.description != exception.description or last_exception.reason_id != exception.reason_id:
                order = workflow.order_id
                order_data = order._get_order(event='exception')
                line_details = order_data['details']
                order_data = workflow_unit._get_order_data(workflow, order_data)
                order_data['details'] = line_details
                order._send_to_event_bridge(order_data)
            # exception email is the most recent message sent with type 'comment'
            exception.write({'message_id': fulfillment.message_ids.filtered(lambda m: m.message_type == 'comment')[0].id})

        return ret_val
