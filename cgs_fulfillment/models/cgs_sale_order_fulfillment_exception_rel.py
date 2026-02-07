from odoo import models, fields, api
from odoo.exceptions import ValidationError


class CgsSaleOrderFulfillmentExceptionRel(models.Model):
    _name = 'cgs.sale.order.fulfillment.exception.rel'
    _description = 'CGS Sale Order to Exception Reason Relationship'

    reason_id = fields.Many2one('cgs.fulfillment.exception.reason', string='Fulfillment Exception')
    order_id = fields.Many2one('sale.order', string='Sale Order')
    # TODO: fulfillment_id DEPRECATED -- not removing now because the fulfillment_id data in the existing rows is
    #  needed to back fill workflow_id field. However, in the next release it should be removed. fulfillment_id can
    #  be accessed with workflow_id.get_subtask()
    fulfillment_id = fields.Many2one('cgs.fulfillment.base', string='Fulfillment')
    workflow_id = fields.Many2one('cgs.fulfillment.workflow', string='Workflow')

    exception_date = fields.Datetime(string='Exception Date', readonly=True)
    resolved_date = fields.Datetime(string='Resolved Date', readonly=True)
    exception_type = fields.Char(string='Exception Type', readonly=True, store=True)

    is_resolved = fields.Boolean(compute='_compute_is_resolved', readonly=True, store=True)
    is_editable = fields.Boolean(compute='_compute_is_editable', readonly=True, store=False)
    name = fields.Char(compute='_compute_name', readonly=True, store=False)
    emailed_date = fields.Text(string="Emailed Date", compute='_compute_emailed_date', readonly=True)
    description = fields.Text(string="Exception Message", readonly=True)
    message_id = fields.Many2one('mail.message', string='Message', readonly=True, store=True)
    reminder_ids = fields.One2many('cgs.fulfillment.exception.reminder', compute='_compute_reminder_ids', readonly=True, store=False)
    reminders_sent_length = fields.Integer(string='Reminders Sent', compute='_compute_reminders_sent_length', readonly=True, store=False)

    @api.depends('resolved_date')
    def _compute_is_resolved(self):
        for record in self:
            record.is_resolved = bool(record.resolved_date)

    def action_resolve_exception(self):
        for record in self:
            record.resolved_date = fields.Datetime.now()
            record.is_resolved = True
    def _compute_name(self):
        for record in self:
            record.name = f'({record.reason_id.code}) {record.reason_id.name}'

    def _compute_emailed_date(self):
        for record in self:
            if not record.message_id:
                record.emailed_date = ''
                continue
            formatted_date = record.message_id.date.strftime("%Y-%m-%d") if record.message_id.date else ''
            if formatted_date:
                reply_to = record.message_id.reply_to or ''
                reminder_count = len(record.reminder_ids)
                reminder = f"(Reminders Sent: {reminder_count})" if reminder_count else ""
                record.emailed_date = f"{formatted_date}{reminder} | {reply_to}"
    def find_reminder_mail_template(self):

        fulfillment_type = self.workflow_id._get_subtask()._name
        account = self.order_id.ordered_by_parent_id

        # Mapping fulfillment types to partner fields
        partner_template_field_map = {
            'cgs.fulfillment.boat': 'exception_reminder_email_template_boat_id',
            'cgs.fulfillment.dba': 'exception_reminder_email_template_dba_id',
            'cgs.fulfillment.unit': 'exception_reminder_email_template_unit_id',
        }

        if fulfillment_type not in partner_template_field_map:
            raise ValidationError(f"Unknown fulfillment type: {fulfillment_type}")

        template = getattr(account, partner_template_field_map[fulfillment_type], False)

        if not template:
            xmlid_map = {
            'cgs.fulfillment.boat': 'cgs_fulfillment.mail_template_fulfillment_exception_reminder_boat',
            'cgs.fulfillment.dba': 'cgs_fulfillment.mail_template_fulfillment_exception_reminder_dba',
            'cgs.fulfillment.unit': 'cgs_fulfillment.mail_template_fulfillment_exception_reminder_unit',
            }

            xmlid = xmlid_map.get(fulfillment_type)

            if not xmlid:
                raise ValidationError(f"No default reminder email template defined for {fulfillment_type}")

            try:
                template = self.env.ref(xmlid)
            except ValueError:
                raise ValidationError(f"Default reminder template XML ID '{xmlid}' not found")

        return template

    def _compute_reminder_ids(self):
        for record in self:
            record.reminder_ids = self.env['cgs.fulfillment.exception.reminder'].search(
                [('fulfillment_exception_rel_id', '=', record.id)])

    def write(self, vals):
        res = super(CgsSaleOrderFulfillmentExceptionRel, self).write(vals)
        return res

    def _compute_reminders_sent_length(self):
        for exception in self:
            exception.reminders_sent_length = len(exception.reminder_ids.ids)

    def _compute_is_editable(self):
        for exception in self:
            if self.env.user.has_group('base.group_system'):
                exception.is_editable = True
            else:
                exception.is_editable = False
