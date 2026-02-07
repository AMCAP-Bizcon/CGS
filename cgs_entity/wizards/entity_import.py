# Copyright 2016 Cédric Pigeon, ACSONE SA/NV (<http://acsone.eu>)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).

from odoo import api, fields, models
import base64


class EntityImport(models.TransientModel):
    _name = "entity.import"
    _description = "Entity Import"

    partner_id = fields.Many2one('res.partner', string='Company', required=True)
    file_upload = fields.Binary()

    def import_action(self):
        file = base64.b64decode(self.file_upload)
        file_string = file.decode('utf-8')
        lines = file_string.split("\n")
        if len(lines) > 1:
            for i in range(1,len(lines)):
                row = lines[i].split(",")
                if len(row) > 1:
                    entity_name = row[0].strip()
                    entity_jurisdiction = row[1].strip()
                    rec = self.env['cgs.entity'].search([('partner_id', '=', self.partner_id.id), ('name', '=', entity_name)])
                    if rec:
                        print(f"Record already exists for {self.partner_id.name} --- {entity_name}")
                    else:
                        state_rec = self.env['res.country.state'].search([('name', '=', entity_jurisdiction)])
                        print(state_rec)
                        print(state_rec.id)
                        self.env["cgs.entity"].create({"partner_id": self.partner_id.id, "name": entity_name, "state_id": state_rec.id})
        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }
