import logging
from odoo import fields, models, api, Command

_logger = logging.getLogger(__name__)


class CgsOrderWizardAuditSelection(models.TransientModel):
    _inherit = 'cgs.order.wizard.audit.selection'

    gems_entity_id = fields.Char(string="GEMS Entity ID")
    entity_gems_entity_id = fields.Char(
        related="entity_id.gems_entity_id",
        store=False,
        readonly=True,
    )

    @api.onchange('entity_id')
    def _set_gems_entity_id(self):
        for record in self:
            if record.entity_id and record.entity_id.gems_entity_id:
                record.gems_entity_id = record.entity_id.gems_entity_id
            else:
                record.gems_entity_id = False

    def action_add_line_item(self):
        result = super().action_add_line_item()
        gems_entity_id_value = self.entity_id.gems_entity_id if self.entity_id.gems_entity_id else self.gems_entity_id
        for line_item in self.line_item_ids:
            if line_item.entity_id.id == self.entity_id.id:
                line_item.gems_entity_id = self.gems_entity_id =  gems_entity_id_value
        return result

    def _prepare_line_command(self, row, date_mode):
        vals = super()._prepare_line_command(row, date_mode)
        vals['gems_entity_id'] = self.convert_cell_value_to_string(row[9].value)
        return vals

    def _prepare_audit_info_data(self, order, line_item_id, jurisdiction_ptav_id):
        vals = super()._prepare_audit_info_data(order, line_item_id, jurisdiction_ptav_id)
        vals['gems_entity_id'] = line_item_id.gems_entity_id
        return vals


class CgsOrderWizardAuditLineItem(models.TransientModel):
    _inherit = 'cgs.order.wizard.audit.line.item'

    gems_entity_id = fields.Char(string="GEMS Entity ID", readonly=False)
