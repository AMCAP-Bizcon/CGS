import logging

from odoo import models, api, Command

_logger = logging.getLogger(__name__)

class IrFieldConverter(models.AbstractModel):
    _inherit = 'ir.fields.converter'

    @api.model
    def _str_to_many2many(self, model, field, value):
        def split(value):
            delimiter = "|"
            return [item.strip() for item in value.split(delimiter)]

        #Custom Fields to gather if any fields need to be added.
        custom_fields = [
            "entity_selection",
            "jurisdiction_selection",
            "document_type_selection",
            "case_type_selection",
            "condition_ids",
        ]
        # Common for all the models .
        model_name = [
            "cgs.routing.conditions",
            "cgs.routing.rules"
        ]

        if self.env.context.get("import_file") and model._name in model_name and field.name in custom_fields:
            [record] = value
            subfield, warnings = self._referencing_subfield(record)
            ids = []

            for reference in split(record[subfield]):
                id, _, ws = self.db_id_for(model, field, subfield, reference)
                ids.append(id)
                warnings.extend(ws)

            if field.name in self._context.get('import_set_empty_fields', []) and any([id is None for id in ids]):
                ids = [id for id in ids if id]
            elif field.name in self._context.get('import_skip_records', []) and any([id is None for id in ids]):
                return None, warnings
            if self._context.get('update_many2many'):
                return [Command.link(id) for id in ids], warnings
            else:
                return [Command.set(ids)], warnings
        return super()._str_to_many2many(model, field, value)
