from odoo import models, fields, api
from odoo.exceptions import ValidationError
import logging

_logger = logging.getLogger(__name__)


class CgsRoutingCustomParameter(models.Model):
    _name = 'cgs.routing.custom.parameter'
    _description = 'CGS Routing Custom Parameter'
    _inherit = ['mail.thread', 'cgs.routing.audit.logs.mixin']
    _rec_name = 'name'
    _fields_to_track = {'name', 'value_ids'}
    _audit_log_one_by_one = True
    _audit_post_message = True

    _sql_constraints = [
        ('unique_name_per_account',
         'UNIQUE(name, account_id)',
         'Duplicate custom parameter name: Each custom parameter name must be unique within the same account.')
    ]

    name = fields.Char(string="Parameter Name", required=True, tracking=True)
    account_id = fields.Many2one('res.partner', string="Account")
    value_ids = fields.One2many('cgs.routing.custom.parameter.values', 'custom_parameter_id', string="Values",
                                required=True)

    value_list = fields.Char(
        string="Values",
        compute="_compute_value_list",
        store=False
    )

    @api.constrains('value_ids')
    def _check_at_least_one_value(self):
        for record in self:
            if not record.value_ids:
                raise ValidationError("At least one Value must be added to the custom parameter.")

    @api.depends('value_ids.value')
    def _compute_value_list(self):
        """
        For tree view, to show comma separated values
        """
        for rec in self:
            rec.value_list = ', '.join(val.value for val in rec.value_ids if val.value)

    def confirm_unlink(self):
        res = self.env.ref("cgs_rules_engine.action_routing_custom_parameter_delete").read()[0]
        res["res_id"] = self.id
        return res

    def action_hard_delete(self):
        for record in self:
            # Check if the parameter is used in any conditions before allowing deletion
            self._check_parameter_usage()

            _logger.info(f"Deleting custom parameter '{record.name}' (ID: {record.id})")
            self.env['cgs.routing.audit.logs'].log_deletion(record)
            record.unlink()

    def write(self, vals):
        """
        Override the write method to log changes in fields for conditions page,
        handle many-to-many relationships, and validate deleted records.
        """

        # If trying to change the name, check if the parameter is used in conditions
        if 'name' in vals:
            self._check_parameter_usage()

        result = super(CgsRoutingCustomParameter, self).write(vals)

        return result

    def _check_parameter_usage(self):
        """
        Check if the custom parameter is used in routing conditions.
        If it is, prevent deletion or modification of the parameter name.
        """
        for record in self:
            referencing_conditions = self.env['cgs.routing.conditions'].search([
                ('custom_parameter_selection', '=', record.id)
            ])
            if referencing_conditions:
                condition_names = ", ".join(referencing_conditions.mapped('name'))
                raise ValidationError(
                    f"The custom parameter '{record.name}' cannot be deleted or renamed as it is being used in the following condition(s): {condition_names}."
                )

    @api.ondelete(at_uninstall=False)
    def _check_usage_on_delete(self):
        self._check_parameter_usage()

    @api.constrains('name')
    def _check_usage_on_name_change(self):
        self._check_parameter_usage()

    @api.model
    def create(self, vals):
        """
        Prevents record creation via import for the Custom Parameter model.
        """
        is_importing = self.env.context.get('import_file', False)

        if is_importing:
            raise ValidationError(
                f"Import feature not available for Custom Parameter Model "
            )

        record = super(CgsRoutingCustomParameter, self).create(vals)

        self.env['cgs.routing.audit.logs'].log_creation(record)

        return record
