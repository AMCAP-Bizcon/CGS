from odoo import fields, models, api
from odoo.exceptions import ValidationError
from odoo.addons.cgs.const import ORDER_LINE_MAX_QTY, PRODUCT_NAME_BOAT_CLASS_1_1_YEAR, \
    PRODUCT_NAME_BOAT_CLASS_1_3_YEAR, \
    PRODUCT_NAME_BOAT_CLASS_2_1_YEAR, PRODUCT_NAME_BOAT_CLASS_2_3_YEAR, PRODUCT_NAME_BOAT_CLASS_3_1_YEAR, \
    PRODUCT_NAME_BOAT_CLASS_3_3_YEAR, PRODUCT_NAME_BOAT_CLASS_4_1_YEAR, PRODUCT_NAME_BOAT_CLASS_4_3_YEAR, \
    PRODUCT_NAME_BOAT_CLASS_A_1_YEAR, PRODUCT_NAME_BOAT_CLASS_A_3_YEAR, PRODUCT_NAME_BOAT_COURIER_DOMESTIC, \
    PRODUCT_NAME_BOAT_COURIER_INTERNATIONAL
from odoo.addons.cgs_order_wizard.const import ORDER_TEMPLATE_BOATS


class CgsOrderWizardBoat(models.TransientModel):
    _name = 'cgs.order.wizard.boat'
    _inherit = 'cgs.order.wizard.base'
    _description = 'Boats'

    duration = fields.Selection(default='1_year', selection=[('1_year', '1 Year'), ('3_year', '3 Year')])

    qty_a = fields.Integer(default=0, string='Class A – Less than 16\'')
    qty_1 = fields.Integer(default=0, string='Class 1 – 16’ or over – less than 26\'')
    qty_2 = fields.Integer(default=0, string='Class 2 – 26’ or over – less than 40\'')
    qty_3 = fields.Integer(default=0, string='Class 3 – 40’ or over – less than 65\'')
    qty_4 = fields.Integer(default=0, string='Class 4 – 65’ or greater\'')

    courier_fees = fields.Selection(string='Include Courier Fees',
                                    selection=[('domestic', 'Domestic'), ('international', 'International')])

    state = fields.Selection(default='boats')

    is_new_boat_registration = fields.Selection([('1', 'Yes'), ('0', 'No')], store=True)

    def _create_order_lines(self, order_id, entity_id):
        if self.qty_a > 0 or self.qty_1 > 0 or self.qty_2 > 0 or self.qty_3 > 0 or self.qty_4 > 0:
            if not self.is_new_boat_registration:
                raise ValidationError('Please select if this is new boat registration.')
        if self.qty_a > 0:
            if self.duration == '1_year':
                order_id._create_order_line(PRODUCT_NAME_BOAT_CLASS_A_1_YEAR, quantity=self.qty_a)
            else:
                order_id._create_order_line(PRODUCT_NAME_BOAT_CLASS_A_3_YEAR, quantity=self.qty_a)

        if self.qty_1 > 0:
            if self.duration == '1_year':
                order_id._create_order_line(PRODUCT_NAME_BOAT_CLASS_1_1_YEAR, quantity=self.qty_1)
            else:
                order_id._create_order_line(PRODUCT_NAME_BOAT_CLASS_1_3_YEAR, quantity=self.qty_1)

        if self.qty_2 > 0:
            if self.duration == '1_year':
                order_id._create_order_line(PRODUCT_NAME_BOAT_CLASS_2_1_YEAR, quantity=self.qty_2)
            else:
                order_id._create_order_line(PRODUCT_NAME_BOAT_CLASS_2_3_YEAR, quantity=self.qty_2)

        if self.qty_3 > 0:
            if self.duration == '1_year':
                order_id._create_order_line(PRODUCT_NAME_BOAT_CLASS_3_1_YEAR, quantity=self.qty_3)
            else:
                order_id._create_order_line(PRODUCT_NAME_BOAT_CLASS_3_3_YEAR, quantity=self.qty_3)

        if self.qty_4 > 0:
            if self.duration == '1_year':
                order_id._create_order_line(PRODUCT_NAME_BOAT_CLASS_4_1_YEAR, quantity=self.qty_4)
            else:
                order_id._create_order_line(PRODUCT_NAME_BOAT_CLASS_4_3_YEAR, quantity=self.qty_4)

        if self.courier_fees:
            if self.courier_fees == 'domestic':
                order_id._create_order_line(PRODUCT_NAME_BOAT_COURIER_DOMESTIC)
            elif self.courier_fees == 'international':
                order_id._create_order_line(PRODUCT_NAME_BOAT_COURIER_INTERNATIONAL)

    @api.constrains('qty_1', 'qty_2', 'qty_3', 'qty_4', 'qty_a')
    def _constrains_entities(self):
        if self.wizard_id.order_template == ORDER_TEMPLATE_BOATS:
            if self.qty_a < 1 and self.qty_1 < 1 and self.qty_2 < 1 and self.qty_3 < 1 and self.qty_4 < 1:
                raise ValidationError('Please select at least one boat registration.')
        if self.qty_a > ORDER_LINE_MAX_QTY or self.qty_1 > ORDER_LINE_MAX_QTY or self.qty_2 > ORDER_LINE_MAX_QTY or \
                self.qty_3 > ORDER_LINE_MAX_QTY or self.qty_4 > ORDER_LINE_MAX_QTY:
            raise ValidationError('Please limit quantities for each class to ' + str(ORDER_LINE_MAX_QTY))

    def action_next(self):
        return self.wizard_id._navigate_summary()

    def action_previous(self):
        if self.wizard_id.order_template == ORDER_TEMPLATE_BOATS:
            return self.wizard_id._navigate_configuration()
        else:
            return self.wizard_id._navigate_qualifications()
