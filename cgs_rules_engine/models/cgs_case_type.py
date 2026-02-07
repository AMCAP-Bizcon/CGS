from odoo import models, fields, api
import logging

_logger = logging.getLogger(__name__)

class CaseType(models.Model):
    _name = 'cgs.case.type'
    _description = 'Case Type'

    name = fields.Char(string='Name', required=True)
    description = fields.Text(string='Description')
    active = fields.Boolean(string='Active', default=True)

    @api.model
    def create(self, vals):
        if 'name' in vals:
            # Search for both active and inactive records
            existing = self.with_context(active_test=False).search(
                [('name', '=ilike', vals['name'])], limit=1
            )
            if existing:
                _logger.info(f"Overwriting existing record: '{vals['name']}' (case-insensitive match).")
                existing.write(vals)
                return existing

        return super(CaseType, self).create(vals)

    def write(self, vals):
        if 'name' in vals:
            existing = self.search([('name', '=ilike', vals['name']), ('id', '!=', self.id)], limit=1)
            if existing:
                _logger.info(f"Overwriting existing record: '{vals['name']}' (case-insensitive match).")
                existing.write(vals)
                return existing

        return super(CaseType, self).write(vals)

    @api.model
    def import_case_types(self, case_type_data):
        """ Imports and handles case type records by updating existing records or creating new ones.
            For each entry in `case_type_data`, this method searches for an existing case type by name (case-insensitive).
            If found, it updates the existing record; otherwise, it creates a new one. This ensures that case types are uniquely
            maintained without duplicates. """
        for data in case_type_data:
            case_type_name = data.get('name')
            existing_case_type = self.search([('name', '=ilike', case_type_name)], limit=1)

            if existing_case_type:
                _logger.info(f"Updating existing case type: '{case_type_name}'")
                existing_case_type.write(data)
            else:
                _logger.info(f"Creating new case type: '{case_type_name}'")
                self.create(data)

    def confirm_unlink(self):
        res = self.env.ref("cgs_rules_engine.action_cgs_case_types_delete").read()[0]
        res["res_id"] = self.id
        return res

    def action_deactivate(self):
        for record in self:
            if record.active:
                record.active = False
                _logger.info(f"Record '{record.name}' deactivated.")