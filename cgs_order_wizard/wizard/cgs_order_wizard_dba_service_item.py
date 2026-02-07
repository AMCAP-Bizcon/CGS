from odoo import fields, models, api
from odoo.addons.cgs.const import SUB_JURISDICTION_ATTR_NAME, JURISDICTION_ATTR_NAME, \
    JURISDICTION_TYPE_ATTR_NAME, PRODUCT_NAME_PUBLICATION


class CgsOrderWizardDbaServiceItem(models.TransientModel):
    _name = 'cgs.order.wizard.dba.service.item'
    _inherit = ['jurisdiction.mixin']
    _description = 'Dba Service Items '

    wizard_service_id = fields.Many2one('cgs.order.wizard.dba.service', string='Wizard Service')
    service = fields.Many2one('product.template', string='Service')

    name = fields.Char(string='DBA Name')
    publication = fields.Boolean(string='Publication')
    show_publication_button = fields.Boolean(default=False)

    jurisdiction_id = fields.Many2one(comodel_name='product.template.attribute.value', string='Jurisdiction', required=False)
    is_multiple_jurisdiction_selected = fields.Boolean(default=False)

    def _create_dba_order_line(self, order_id, entity_id):
        line = order_id._create_order_line(self.service.name, entity_id, jurisdiction=self.jurisdiction_id,
                                    jurisdiction_type=self.jurisdiction_type_id, sub_jurisdiction=self.sub_jurisdiction_id)
        line.dba_id.update({
            'name': self.name
        })

        if self.publication:
            publication_line = order_id._create_order_line(PRODUCT_NAME_PUBLICATION, entity_id, jurisdiction=self.jurisdiction_id,
                                    jurisdiction_type=self.jurisdiction_type_id, sub_jurisdiction=self.sub_jurisdiction_id)
            publication_line.dba_id.update({
                'name': self.name
            })
