from odoo import api, models

class CgsRoutingAuditLogsMixin(models.AbstractModel):

    _name = 'cgs.routing.audit.logs.mixin'
    _description = 'Reusable Audit Log Mixin'

    _fields_to_track = None
    _audit_log_one_by_one = False  # Can be overridden per model
    _audit_post_message = False  # Optional: chatter posting flag

    def write(self, vals):
        """
        Generic write override to log field changes.
        Tracks fields defined in _fields_to_track.
        """

        AuditLogs = self.env['cgs.routing.audit.logs']
        changed_fields = self._fields_to_track & set(vals.keys())

        old_values_map = AuditLogs.get_tracking_values(self, changed_fields)
        res = super().write(vals)
        new_values_map = AuditLogs.get_tracking_values(self, changed_fields)
        for field in list(changed_fields):
            old_val = old_values_map.get(field)
            new_val = new_values_map.get(field)

            if old_val == new_val:
                changed_fields.remove(field)
        self.log_changes(changed_fields, old_values_map, new_values_map)

        return res

    def log_changes(self, changed_fields, old_values_map, new_values_map):
        AuditLogs = self.env['cgs.routing.audit.logs']
        for record in self:
            changes = []
            for field_name in changed_fields:
                old_value, new_value, message = AuditLogs.field_change_log(self, field_name, old_values_map,
                                                                           new_values_map)
                if self._audit_log_one_by_one:
                    record.record_post_audit_log(message)
                else:
                    changes.append(f"<li>{message}</li>")
            if changes:
                message = f"{record._description} record <b>{record.display_name}</b> was <b>updated</b>:<ul>{''.join(changes)}</ul>"
                record.record_post_audit_log(message)

    def record_post_audit_log(self, message):
        self.env['cgs.routing.audit.logs'].new_log(self, message)
        if self._audit_post_message and hasattr(self, 'message_post'):
            self.message_post(body=message)

