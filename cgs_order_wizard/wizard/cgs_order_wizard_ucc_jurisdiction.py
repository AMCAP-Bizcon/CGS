from odoo import fields, models, api
from odoo.addons.cgs.const import UCC_PRODUCTS, SUB_JURISDICTION_ATTR_NAME, JURISDICTION_ATTR_NAME, \
    JURISDICTION_TYPE_ATTR_NAME


class CgsOrderWizardUccJurisdiction(models.TransientModel):
    _name = 'cgs.order.wizard.ucc.jurisdiction'
    _description = 'UCC Jurisdiction'

    jurisdiction_id = fields.Many2one(comodel_name='product.template.attribute.value', string='State', required=True)

    sub_jurisdiction_id = fields.Many2one(comodel_name='product.template.attribute.value', string='Sub Jurisdiction')

    valid_sub_jurisdiction_ids = fields.One2many(
        'product.template.attribute.value',
        compute='_compute_valid_sub_jurisdiction_ids'
    )

    jurisdiction_type_id = fields.Many2one(comodel_name='product.template.attribute.value', string='Jurisdiction Type')

    valid_jurisdiction_type_ids = fields.One2many(
        'product.template.attribute.value',
        compute='_compute_valid_jurisdiction_type_ids'
    )

    wizard_service_id = fields.Many2one('cgs.order.wizard.service', string='Wizard Service')

    service = fields.Many2one(related='wizard_service_id.service')

    prod_tmpl_jurisdiction_enabled = fields.Boolean(compute="_compute_attribute_enabled")
    prod_tmpl_sub_jurisdiction_enabled = fields.Boolean(compute="_compute_attribute_enabled")
    prod_tmpl_jurisdiction_type_enabled = fields.Boolean(compute="_compute_attribute_enabled")

    def _update_sub_jurisdiction(self):
        ids = False
        if self.jurisdiction_id and self.service:
            domain = [
                {
                    "value_id": self.jurisdiction_id.id,
                    "attribute_name": JURISDICTION_ATTR_NAME
                }
            ]
            ids = self.service.get_valid_attribute_values(domain, attribute_name=SUB_JURISDICTION_ATTR_NAME)
        return ids

    @api.onchange('jurisdiction_id', 'service')
    def _compute_valid_sub_jurisdiction_ids(self):
        for record in self:
            record.valid_sub_jurisdiction_ids = record._update_sub_jurisdiction()
            if record.sub_jurisdiction_id not in record.valid_sub_jurisdiction_ids:
                record.sub_jurisdiction_id = None
                record.jurisdiction_type_id = None

    # As per discussion for now copying method from sale_order_line later will refactor to single function
    @api.onchange('service')
    def _compute_attribute_enabled(self):
        for record in self:
            if record.service:
                record.prod_tmpl_jurisdiction_enabled = record.service._attribute_line_enabled(
                    JURISDICTION_ATTR_NAME
                )

                record.prod_tmpl_sub_jurisdiction_enabled = record.service._attribute_line_enabled(
                    SUB_JURISDICTION_ATTR_NAME
                )

                record.prod_tmpl_jurisdiction_type_enabled = record.service._attribute_line_enabled(
                    JURISDICTION_TYPE_ATTR_NAME
                )
            else:
                record.prod_tmpl_jurisdiction_enabled = False
                record.prod_tmpl_sub_jurisdiction_enabled = False
                record.prod_tmpl_jurisdiction_type_enabled = False

    def _update_jurisdiction_type_ids(self):
        ids = False
        if self.jurisdiction_id and self.service and self.sub_jurisdiction_id:
            domain = [
                {
                    "value_id": self.jurisdiction_id.id,
                    "attribute_name": JURISDICTION_ATTR_NAME
                },
                {
                    "value_id": self.sub_jurisdiction_id.id,
                    "attribute_name": SUB_JURISDICTION_ATTR_NAME
                }
            ]
            ids = self.service.get_valid_attribute_values(domain, attribute_name=JURISDICTION_TYPE_ATTR_NAME)
        return ids

    @api.onchange('sub_jurisdiction_id', 'jurisdiction_id', 'service')
    def _compute_valid_jurisdiction_type_ids(self):
        for record in self:
            record.valid_jurisdiction_type_ids = record._update_jurisdiction_type_ids()
            if record.jurisdiction_type_id not in record.valid_jurisdiction_type_ids:
                record.jurisdiction_type_id = None
