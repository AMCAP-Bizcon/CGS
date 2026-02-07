from odoo import models, fields, api
from odoo.exceptions import ValidationError
from odoo.addons.cgs.const import DBA_PRODUCTS_ENABLE_FOR_PUBLICATION

class CgsOrderWizardAddDbaService(models.TransientModel):
    _name = 'cgs.order.wizard.dba.service'
    _inherit = ['cgs.order.wizard.base', 'jurisdiction.mixin']
    _description = 'Add DBA service'

    state = fields.Selection(default='services')
    service = fields.Many2one('product.template', string='Service',
                                domain=lambda self: self.filter_for_dba_products())

    name = fields.Char(string='DBA Name')
    publication = fields.Boolean(default=False, string='Publication')
    show_publication_button = fields.Boolean(default=False, compute='_compute_show_publication')

    jurisdiction_id = fields.Many2many(comodel_name='product.template.attribute.value',  relation='cgs_order_wizard_dba_jurisdiction_rel')
    default_sub_jurisdiction = fields.Char(string="Sub Jurisdiction", default='Secretary Of State')
    default_jurisdiction_type = fields.Char(string="Jurisdiction Type", default='State')

    is_multiple_jurisdiction_selected = fields.Boolean(
        string='Is Multiple Jurisdictions',
        compute='_compute_is_multiple_jurisdiction_selected',
        store=True
    )

    line_items = fields.One2many('cgs.order.wizard.dba.service.item', "wizard_service_id", tracking=True)

    @api.depends('service')
    def _compute_show_publication(self):
        for record in self:
            if record.service and record.service.name in DBA_PRODUCTS_ENABLE_FOR_PUBLICATION:
                record.show_publication_button = True
            else:
                record.show_publication_button = False

    @api.depends('jurisdiction_id')
    def _compute_is_multiple_jurisdiction_selected(self):
        """ Determines if multiple jurisdictions are selected. """
        for record in self:
            record.is_multiple_jurisdiction_selected = len(record.jurisdiction_id) > 1

    def action_create_line_items(self):
        """ Creates line items based on the DBA service selected. """
        if not self.service:
            raise ValidationError('Service name is required')
        if self.jurisdiction_id:
            for jurisdiction_id in self.jurisdiction_id:
                jurisdiction_attribute_values = self.calculate_jurisdiction_attribute_values(jurisdiction_id)
                self.env['cgs.order.wizard.dba.service.item'].create({
                    'wizard_service_id': self.id,
                    'service': self.service.id,
                    'name': self.name,
                    'publication': self.publication,
                    'show_publication_button': self.show_publication_button,
                    'jurisdiction_id': jurisdiction_id.id,
                    'jurisdiction_type_id': jurisdiction_attribute_values['jurisdiction_type_id'],
                    'sub_jurisdiction_id': jurisdiction_attribute_values['sub_jurisdiction_id'],
                })
        self.service = False
        self.jurisdiction_id = [(5, 0, 0)]  # Reset selected jurisdictions after line item creation
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'view_mode': 'form',
            'res_id': self.id,
            'target': 'new',
        }

    def filter_for_dba_products(self):
        """ Filters products that are related to DBA. """
        dba_product_templates = self.env['product.template'].get_dba_products()
        return [('id', 'in', dba_product_templates.ids)]

    def _create_order_lines(self, order_id, entity_id):
        """Validate at least one line item is present"""
        if not self.line_items or not len(self.line_items):
            raise ValidationError('At least one line item is required to create a DBA quote.')

        """ Creates order lines for DBA service items. """
        for line_item in self.line_items:
            line_item._create_dba_order_line(order_id, entity_id)

    def action_previous(self):
        """ Navigates to the previous wizard step. """
        return self.wizard_id._navigate_configuration()

    def calculate_jurisdiction_attribute_values(self, jurisdiction_id):
        '''
        If multiple jurisdiction are selected in DBA wizard then default jurisdictionType to state and
        subJurisdiction to secretory of state if not present then set to none
        '''
        if self.is_multiple_jurisdiction_selected and jurisdiction_id and self.service:
            jurisdiction_products = self.env['product.product'].search(
                [
                    ('product_tmpl_id', '=', self.service.id),
                    ('jurisdiction_name', '=', jurisdiction_id.name),
                    '|',
                    ('jurisdiction_type_name', '=', 'State'),
                    ('sub_jurisdiction_name', 'ilike', jurisdiction_id.name)
                ]
            )

            jurisdiction_type = jurisdiction_products.mapped('product_template_attribute_value_ids').filtered(
                lambda attr: attr.attribute_id.name == 'Jurisdiction Type'
            ).mapped('id')

            sub_jurisdiction = jurisdiction_products.mapped('product_template_attribute_value_ids').filtered(
                lambda attr: attr.attribute_id.name == 'Sub Jurisdiction'
            ).mapped('id')

            return {'jurisdiction_type_id': jurisdiction_type[0] if jurisdiction_type and len(jurisdiction_type) else None,
                    'sub_jurisdiction_id':sub_jurisdiction[0] if sub_jurisdiction and len(sub_jurisdiction) else None}
        else:
            return {'jurisdiction_type_id': self.jurisdiction_type_id.id if self.jurisdiction_type_id else False,
                    'sub_jurisdiction_id': self.sub_jurisdiction_id.id if self.sub_jurisdiction_id else False}