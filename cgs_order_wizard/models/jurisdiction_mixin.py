from odoo import models, fields, api
from odoo.addons.cgs.const import SUB_JURISDICTION_ATTR_NAME, JURISDICTION_ATTR_NAME, \
    JURISDICTION_TYPE_ATTR_NAME, PRODUCT_NAME_DBA_REGISTRATION, PRODUCT_NAME_DBA_SEARCH

class JurisdictionMixin(models.AbstractModel):
    _name = 'jurisdiction.mixin'
    _description = 'Mixin for Jurisdiction Handling'

    jurisdiction_type_id = fields.Many2one(comodel_name='product.template.attribute.value', string='Jurisdiction Type')
    sub_jurisdiction_id = fields.Many2one(comodel_name='product.template.attribute.value', string='Sub Jurisdiction')

    prod_tmpl_jurisdiction_enabled = fields.Boolean(compute="_compute_attribute_enabled")
    prod_tmpl_sub_jurisdiction_enabled = fields.Boolean(compute="_compute_attribute_enabled")
    prod_tmpl_jurisdiction_type_enabled = fields.Boolean(compute="_compute_attribute_enabled")

    valid_jurisdiction_type_ids = fields.One2many(
        'product.template.attribute.value',
        compute='_compute_valid_jurisdiction_type_ids'
    )
    valid_sub_jurisdiction_ids = fields.One2many(
        'product.template.attribute.value',
        compute='_compute_valid_sub_jurisdiction_ids'
    )

    def get_first_jurisdiction(self):
        if not self.jurisdiction_id:
            return False

        if isinstance(self._fields['jurisdiction_id'], fields.Many2many):
            jurisdiction_ids = self.jurisdiction_id.ids
            return jurisdiction_ids[0] if len(jurisdiction_ids) else False

        elif isinstance(self._fields['jurisdiction_id'], fields.Many2one):
            return self.jurisdiction_id.id

        return False

    @api.depends('service')
    def _compute_attribute_enabled(self):
        for record in self:
            if record.service:
                record.prod_tmpl_jurisdiction_enabled = record.service._attribute_line_enabled(JURISDICTION_ATTR_NAME)
                record.prod_tmpl_sub_jurisdiction_enabled = record.service._attribute_line_enabled(
                    SUB_JURISDICTION_ATTR_NAME)
                record.prod_tmpl_jurisdiction_type_enabled = record.service._attribute_line_enabled(
                    JURISDICTION_TYPE_ATTR_NAME)
            else:
                record.prod_tmpl_jurisdiction_enabled = False
                record.prod_tmpl_sub_jurisdiction_enabled = False
                record.prod_tmpl_jurisdiction_type_enabled = False

    def _update_jurisdiction_type_ids(self):
        ids = None
        jurisdiction = self.get_first_jurisdiction()
        if jurisdiction and self.service:
            domain = [
                {"value_id": jurisdiction, "attribute_name": JURISDICTION_ATTR_NAME}
            ]
            ids = self.service.get_valid_attribute_values(domain, attribute_name=JURISDICTION_TYPE_ATTR_NAME)
        return ids if ids and len(ids) else None

    @api.depends('jurisdiction_id', 'service')
    def _compute_valid_jurisdiction_type_ids(self):
        for record in self:
            record.valid_jurisdiction_type_ids = record._update_jurisdiction_type_ids()
            if record.jurisdiction_type_id not in record.valid_jurisdiction_type_ids:
                record.jurisdiction_type_id = None
                record.sub_jurisdiction_id = None

    def _update_sub_jurisdiction(self):
        ids = None
        jurisdiction = self.get_first_jurisdiction()
        if jurisdiction and self.service and self.jurisdiction_type_id:
            domain = [
                {"value_id": jurisdiction, "attribute_name": JURISDICTION_ATTR_NAME},
                {"value_id": self.jurisdiction_type_id.id, "attribute_name": JURISDICTION_TYPE_ATTR_NAME}
            ]
            ids = self.service.get_valid_attribute_values(domain, attribute_name=SUB_JURISDICTION_ATTR_NAME)
        return ids if ids and len(ids) else None

    @api.depends('jurisdiction_type_id', 'jurisdiction_id', 'service')
    def _compute_valid_sub_jurisdiction_ids(self):
        for record in self:
            record.valid_sub_jurisdiction_ids = record._update_sub_jurisdiction()
            if not record.jurisdiction_type_id or record.sub_jurisdiction_id not in record.valid_sub_jurisdiction_ids:
                record.sub_jurisdiction_id = None
