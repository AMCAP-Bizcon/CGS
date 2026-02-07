from odoo import models, fields, _, Command
import base64, io
from openpyxl import load_workbook
from odoo.exceptions import UserError
from odoo.addons.cgs_custom_fields.const import FIELDS_TYPE_XLSX_MAPPING, TARGET_MODELS_XLSX_MAPPING


class CgsCustomFieldsImport(models.TransientModel):
    _name = 'cgs.custom.fields.import'
    _description = 'Custom Fields Import Wizard'

    file = fields.Binary(string='XLSX File', required=True)
    filename = fields.Char(string='Filename')

    partner_id = fields.Many2one('res.partner', string='Partner')

    def action_import_file(self):
        file_data = base64.b64decode(self.file)
        wb = load_workbook(io.BytesIO(file_data), read_only=True)
        custom_fields_sheet_name = "Custom Fields"
        custom_fields_values_sheet_name = 'Custom Fields Values'

        if custom_fields_sheet_name not in wb.sheetnames:
            raise UserError(_(f"Sheet '{custom_fields_sheet_name}' not found in file. Available: {wb.sheetnames}"))

        if custom_fields_values_sheet_name not in wb.sheetnames:
            raise UserError(_(f"Sheet '{custom_fields_values_sheet_name}' not found in file. Available: {wb.sheetnames}"))

        custom_fields_sheet = wb[custom_fields_sheet_name]
        custom_fields_values_sheet = wb[custom_fields_values_sheet_name]

        custom_fields_data = {}
        custom_fields_values_data = {}

        export_id = self.env.ref('cgs_custom_fields.cgs_custom_field_export_mas_report')
        export_ids = [Command.set([export_id.id])]

        first_row = True
        for row in custom_fields_sheet.iter_rows(values_only=True):
            if first_row:
                first_row = False
                continue

            if row[4] not in FIELDS_TYPE_XLSX_MAPPING:
                raise UserError(_(f"Field type '{row[4]}' is not valid"))

            if row[5] not in TARGET_MODELS_XLSX_MAPPING:
                raise UserError(_(f"Field type '{row[5]}' is not valid"))

            if row[8] and row[8] not in custom_fields_data:
                raise UserError(_(f"Parent field '{row[8]}' not found"))

            custom_field = self.env['cgs.custom.field'].create({
                'name': row[2],
                'description': row[3] if row[3] else row[2],
                'partner_id': self.partner_id.id if self.partner_id else False,
                'field_type': FIELDS_TYPE_XLSX_MAPPING[row[4]],
                'is_active': True if row[6] else False,
                'export_ids': export_ids if row[7] == 'Mas Report' else False,
                'target_model': TARGET_MODELS_XLSX_MAPPING[row[5]],
                'parent_field_id': custom_fields_data[row[8]].id if row[8] else False,
            })

            custom_fields_data[row[1]] = custom_field

        first_row = True
        for row in custom_fields_values_sheet.iter_rows(values_only=True):
            if first_row:
                first_row = False
                continue

            if row[2]:

                if row[1] and row[1] not in custom_fields_data:
                    raise UserError(_(f"Custom field '{row[1]}' not found "))

                if row[5] and row[5] not in custom_fields_values_data:
                    raise UserError(_(f"Parent option '{row[5]}' not found "))

                custom_fields_values = self.env['cgs.custom.field.option'].create({
                    'value': row[2],
                    'field_id': custom_fields_data[row[1]].id,
                    'parent_option_id': custom_fields_values_data.get(row[5]).id if row[5] else False
                })

                custom_fields_values_data[row[0]] = custom_fields_values

        return {'type': 'ir.actions.client', 'tag': 'reload'}
