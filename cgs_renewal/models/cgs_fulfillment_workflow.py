from odoo import models, fields, api


class CgsFulfillmentWorkflow(models.Model):
    _inherit = 'cgs.fulfillment.workflow'

    ar_sub_payment_status = fields.Selection(selection=[('paid', 'Paid'),
                                                        ('partially_paid', 'Partially Paid'),
                                                        ('unpaid', 'Unpaid')],
                                             string='AR Sub Payment Status',
                                             compute='_compute_ar_sub_payment_status')

    def _compute_ar_sub_payment_status(self):
        for record in self:
            ar_sub_order_line_id = record.order_line_id.ar_subscription_ids[:1]
            record.ar_sub_payment_status = ar_sub_order_line_id.order_id.payment_status if ar_sub_order_line_id else None



class CgsFulfillmentBase(models.Model):
    _inherit = 'cgs.fulfillment.unit'

    ar_sub_payment_status = fields.Selection(related='parent_id.ar_sub_payment_status')
