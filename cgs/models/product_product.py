from odoo import fields, models, api
from odoo.addons.cgs.const import (
    JURISDICTION_ATTR_NAME,
    FILING_SPEED_ATTR_NAME,
    ENTITY_TYPE_ATTR_NAME,
    SUB_JURISDICTION_ATTR_NAME,
    JURISDICTION_TYPE_ATTR_NAME,
    UCC_PRODUCTS,
    UCC_ADDONS,
    TAT_VALIDATION_MSG
)
from odoo.exceptions import ValidationError


class ProductProduct(models.Model):
    _inherit = 'product.product'

    tat = fields.Integer(string='TAT')
    jurisdiction_name = fields.Char(compute='_compute_jurisdiction_name', search='_search_jurisdiction_name', string="Jurisdiction", store=True)
    jurisdiction_id = fields.Many2one(comodel_name='product.attribute.value', compute='_compute_jurisdiction_name',
                                      store=True, domain=[('attribute_id.name', '=', JURISDICTION_ATTR_NAME)])
    entity_type_name = fields.Char(compute='_compute_entity_type_name', search='_search_entity_type_name', string="Type", store=True)
    filing_speed_name = fields.Char(compute='_compute_filing_speed_name', search='_search_filing_speed_name', string="Speed", store=True)
    sub_jurisdiction_name = fields.Char(compute='_compute_sub_jurisdiction_name', search='_search_sub_jurisdiction_name', string="Sub Jurisdiction", store=True)
    sub_jurisdiction_id = fields.Many2one(comodel_name='product.attribute.value',
                                          compute='_compute_sub_jurisdiction_name', store=True,
                                          domain=[('attribute_id.name', '=', SUB_JURISDICTION_ATTR_NAME)])
    jurisdiction_type_name = fields.Char(compute='_compute_jurisdiction_type_name', search='_search_jurisdiction_type_name', string="Jurisdiction Type", store=True)
    jurisdiction_type_id = fields.Many2one(comodel_name='product.attribute.value',
                                           compute='_compute_jurisdiction_type_name', store=True,
                                           domain=[('attribute_id.name', '=', JURISDICTION_TYPE_ATTR_NAME)])

    ar_filing_state_requirements = fields.Text(string="AR State Filing Requirements", store=True)
    ar_filing_state_req_notes = fields.Text(string="AR State Filing Requirements - Notes", store=True)
    ar_custom_fee_one = fields.Monetary(string="AR Renewal Custom Fee", store=True)
    ar_custom_fee_one_notes = fields.Text(string="AR Renewal Custom Fee - Notes", store=True)
    ar_variant_filing_state_fee = fields.Monetary(string="AR State Filing Fee", store=True)
    ar_variant_filing_state_fee_notes = fields.Text(string="AR State Filing Fee - Notes", store=True)
    ar_variant_filing_state_tax_fee = fields.Monetary(string="AR State Filing Tax Fee", store=True)
    ar_variant_filing_state_convenience_fee = fields.Monetary(string="AR State Filing Convenience Fee", store=True)
    ar_variant_filing_state_penalty = fields.Monetary(string="AR State Filing Penalty", store=True)

    _sql_constraints = [
        (
            'check_tat_positive',
            'CHECK(tat >= 0)',
            TAT_VALIDATION_MSG
        ),
    ]
    def action_show_product_product_multi_create_wizard(self):
        return {
            'name': 'Bulk Create Variants',
            'res_model': 'product.product.wizard',
            'view_mode': 'form',
            'view_id': self.env.ref(
                'cgs.product_product_wizard_form').id,
            'target': 'new',
            'type': 'ir.actions.act_window'
        }

    def do_recompute(self):
        self.env.add_to_compute(self._fields['jurisdiction_name'], self.search([]))
        self.env.add_to_compute(self._fields['entity_type_name'], self.search([]))
        self.env.add_to_compute(self._fields['filing_speed_name'], self.search([]))
        self.env.add_to_compute(self._fields['sub_jurisdiction_name'], self.search([]))
        self.env.add_to_compute(self._fields['jurisdiction_type_name'], self.search([]))
        self.recompute()

    def _search_jurisdiction_name(self, operator, value):
        # this returns multiple ptavs
        ptavs = self.env['product.template.attribute.value'].search(
            [
                ('attribute_id.name', operator, JURISDICTION_ATTR_NAME),
                ('name', 'ilike', value)
            ]
        )
        return [('product_template_attribute_value_ids', 'in', ptavs.ids)]

    def _search_entity_type_name(self, operator, value):
        ptavs = self.env['product.template.attribute.value'].search(
            [
                ('attribute_id.name', '=', ENTITY_TYPE_ATTR_NAME),
                ('name', operator, value)
            ]
        )
        return [('product_template_attribute_value_ids', 'in', ptavs.ids)]

    def _search_filing_speed_name(self, operator, value):
        ptavs = self.env['product.template.attribute.value'].search(
            [
                ('attribute_id.name', '=', FILING_SPEED_ATTR_NAME),
                ('name', operator, value)
            ]
        )
        return [('product_template_attribute_value_ids', 'in', ptavs.ids)]

    def _search_sub_jurisdiction_name(self, operator, value):
        ptavs = self.env['product.template.attribute.value'].search(
            [
                ('attribute_id.name', '=', SUB_JURISDICTION_ATTR_NAME),
                ('name', operator, value)
            ]
        )
        return [('product_template_attribute_value_ids', 'in', ptavs.ids)]

    def _search_jurisdiction_type_name(self, operator, value):
        ptavs = self.env['product.template.attribute.value'].search(
            [
                ('attribute_id.name', '=', JURISDICTION_TYPE_ATTR_NAME),
                ('name', operator, value)
            ]
        )
        return [('product_template_attribute_value_ids', 'in', ptavs.ids)]

    @api.depends("product_template_attribute_value_ids","product_template_variant_value_ids")
    def _compute_jurisdiction_name(self):
        for record in self:
            jurisdiction_ptav = next(
                filter(
                    lambda ptav: ptav.attribute_id.name == JURISDICTION_ATTR_NAME,
                    record.product_template_attribute_value_ids
                ),
                None
            )
            record.jurisdiction_name = jurisdiction_ptav.name if jurisdiction_ptav is not None else ''
            record.jurisdiction_id = jurisdiction_ptav.product_attribute_value_id if jurisdiction_ptav is not None else None

    @api.depends("product_template_attribute_value_ids","product_template_variant_value_ids")
    def _compute_entity_type_name(self):
        for record in self:
            entity_type_ptav = next(
                filter(
                    lambda ptav: ptav.attribute_id.name == ENTITY_TYPE_ATTR_NAME,
                    record.product_template_attribute_value_ids
                ),
                None
            )
            record.entity_type_name = entity_type_ptav.name if entity_type_ptav is not None else ''

    @api.depends("product_template_attribute_value_ids","product_template_variant_value_ids")
    def _compute_filing_speed_name(self):
        for record in self:
            filing_speed_ptav = next(
                filter(
                    lambda ptav: ptav.attribute_id.name == FILING_SPEED_ATTR_NAME,
                    record.product_template_attribute_value_ids
                ),
                None
            )
            record.filing_speed_name = filing_speed_ptav.name if filing_speed_ptav is not None else ''


    @api.depends("product_template_attribute_value_ids","product_template_variant_value_ids")
    def _compute_sub_jurisdiction_name(self):
        for record in self:
            sub_jurisdiction_ptav = next(
                filter(
                    lambda ptav: ptav.attribute_id.name == SUB_JURISDICTION_ATTR_NAME,
                    record.product_template_attribute_value_ids
                ),
                None
            )
            record.sub_jurisdiction_name = sub_jurisdiction_ptav.name if sub_jurisdiction_ptav is not None else ''
            record.sub_jurisdiction_id = sub_jurisdiction_ptav.product_attribute_value_id if sub_jurisdiction_ptav is not None else None


    @api.depends("product_template_attribute_value_ids","product_template_variant_value_ids")
    def _compute_jurisdiction_type_name(self):
        for record in self:
            jurisdiction_type_ptav = next(
                filter(
                    lambda ptav: ptav.attribute_id.name == JURISDICTION_TYPE_ATTR_NAME,
                    record.product_template_attribute_value_ids
                ),
                None
            )
            record.jurisdiction_type_name = jurisdiction_type_ptav.name if jurisdiction_type_ptav is not None else ''
            record.jurisdiction_type_id = jurisdiction_type_ptav.product_attribute_value_id if jurisdiction_type_ptav is not None else None

    def is_ucc_product(self):
        if self.product_tmpl_id.fulfillment_model == 'cgs.fulfillment.ucc':
            return True
        else:
            return False

    @api.constrains('active')
    def _check_archive_access(self):
        if not self.env.user.has_group('sales_team.group_sale_manager') and not self.env.user.has_group(
                'base.group_system'):
            raise ValidationError("You are not authorized to perform this action!")
