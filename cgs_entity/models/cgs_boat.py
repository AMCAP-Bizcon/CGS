import re
from datetime import date
from odoo import api, models, fields
from odoo.exceptions import ValidationError


class Boat(models.Model):
    _name = 'cgs.boat'

    entity_id = fields.Many2one('cgs.entity', required=True)

    name = fields.Char(string="Vessel Name")

    order_line_id = fields.One2many('sale.order.line', 'boat_id')
    item_number = fields.Char(related='order_line_id.item_number')

    status = fields.Selection(required=True, default='active', selection=[
        ('pending', 'Pending'),
        ('active', 'Active'),
        ('cancelled', 'Cancelled'),
    ])

    dl_number = fields.Char(string="DL Number", size=8)

    expiration_date = fields.Date()
    filing_date = fields.Date()

    duration = fields.Selection(selection=[
        ('1_year', '1 Year'),
        ('3_year', '3 Year'),
    ])

    length = fields.Selection(selection=[
        ('class_a', 'Class A – Less than 16\''),
        ('class_1', 'Class 1 – 16’ or over – less than 26\''),
        ('class_2', 'Class 2 – 26’ or over – less than 40\''),
        ('class_3', 'Class 3 – 40’ or over – less than 65\''),
        ('class_4', 'Class 4 – 65’ or greater\''),
    ])

    is_filing_required = fields.Boolean(default=False, store=False)

    @api.constrains('filing_date', 'expiration_date')
    def _validate_dates(self):
        for boat in self:
            if boat.filing_date and boat.expiration_date:
                if boat.expiration_date <= boat.filing_date:
                    raise ValidationError(
                        "Please ensure the boat registration's expiration date is after the filing date.")

    @api.constrains('dl_number')
    def _validate_dates(self):
        for boat in self:
            if boat.dl_number:
                if not re.match('^[a-zA-Z0-9_]+$', boat.dl_number):
                    raise ValidationError(
                        "Please ensure the boat DL Number does not contain special characters.")

    def write(self, vals):
        result = super(Boat, self).write(vals)
        order_line = self.order_line_id
        if 'expiration_date' in vals:
            subscription_dates = {'subscription_end_date': vals['expiration_date']}
            if not order_line.subscription_start_date:
                subscription_dates['subscription_start_date'] = date.today()
            order_line.sudo().update(subscription_dates)
        return result

    def _create_from_order(self, order, line):
        product_name = line.product_template_id.name.casefold()

        if '3 year' in product_name:
            duration = '3_year'
        else:
            duration = '1_year'

        if 'class a' in product_name:
            length = 'class_a'
        elif 'class 1' in product_name:
            length = 'class_1'
        elif 'class 2' in product_name:
            length = 'class_2'
        elif 'class 3' in product_name:
            length = 'class_3'
        else:
            length = 'class_4'

        line.boat_id = self.create({
            'entity_id': order.entity_id.id,
            'status': 'pending',
            'duration': duration,
            'length': length
        })
