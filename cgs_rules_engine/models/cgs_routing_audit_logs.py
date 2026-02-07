from odoo import models, fields, api
import logging

_logger = logging.getLogger(__name__)

class CGSRoutingAuditLogs(models.Model):
    _name = 'cgs.routing.audit.logs'
    _description = 'Audit Logs'
    _rec_name = 'record_name'

    account_id = fields.Many2one('res.partner', string='Account')
    routing_type = fields.Char(string='Routing Type')
    model = fields.Char(string='Model')
    record_name = fields.Char(string='Record Name')
    message = fields.Html(string='Message')
    date = fields.Datetime(string='Date', default=fields.Datetime.now)
    action_type = fields.Selection([
        ('create', 'Created'),
        ('delete', 'Deleted'),
        ('update', 'Updated')
    ], string='Action Type')


    def log_creation(self, record):
        record_name = record.display_name
        self.create({
            'account_id': record.account_id.id,
            'routing_type': record.routing_type if 'routing_type' in record._fields else False,
            'model': record._description,
            'record_name': record_name,
            'message': f'New record created: {record_name}',
            'action_type': 'create',
        })

    def log_deletion(self, record):
        """Log record deletion"""
        record_name = record.display_name

        self.create({
            'account_id': record.account_id.id,
            'routing_type': record.routing_type if 'routing_type' in record._fields else False,
            'model': record._description,
            'record_name': record_name,
            'message': f"Record Deleted: {record_name}",
            'action_type': 'delete',
        })

    def new_log(self, record, message):
        self.create({
            'account_id': record.account_id.id,
            'routing_type': record.routing_type if 'routing_type' in record._fields else False,
            'model': record._description,
            'record_name': record.display_name,
            'message': message,
            'action_type' : 'update'
        })


    def get_tracking_values(self, records, fields_to_track):
        """
        Get values of specified fields for tracking purposes.
        :param records: The recordset to fetch field values from.
        :param fields_to_track: A set of field names to track.
        """
        res = {}
        for field_name in fields_to_track:
            res[field_name] = {}
            for record in records:
                value = record[field_name]
                if isinstance(value, models.BaseModel):
                    value = ', '.join(value.mapped('display_name')) if len(value) > 1 else value.display_name
                res[field_name][record.id] = value or 'None'
        return res

    def field_change_log(self, record, field_name, old_values, new_values):
        """
        Prepare old value, new value, and message for a field change.
        """
        old_value = old_values.get(field_name, {}).get(record.id, 'N/A')
        new_value = new_values.get(field_name, {}).get(record.id, 'N/A')
        message = f"Field '{field_name}' changed from {old_value} <b>to</b> {new_value}."
        return old_value, new_value, message

