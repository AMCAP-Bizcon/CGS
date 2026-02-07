from odoo import models, fields, api
from odoo.exceptions import ValidationError


class CgsDisbursement(models.Model):
    ''' Model for capturing state and other disbursements made during fulfillment
    '''

    _inherit = ['mail.activity.mixin', 'mail.thread']
    _name = 'cgs.fulfillment.disbursement'
    _description = 'Model for capturing state and other disbursements made during fulfillment'
    _check_company_auto = True

    payment_method_id = fields.Many2one('cgs.fulfillment.payment.method', tracking=True, required=True, check_company=True)

    fulfillment_workflow_id = fields.Many2one('cgs.fulfillment.workflow', tracking=True, required=True)

    company_id = fields.Many2one('res.company', 'Company', required=True, default=lambda self: self.env.company)

    date = fields.Date(tracking=True, required=True)

    currency_id = fields.Many2one('res.currency', default=lambda x: x.env.company.currency_id)

    amount = fields.Monetary(tracking=True, required=True, currency_field='currency_id')

    check_number = fields.Char(tracking=True)

    payee_id = fields.Many2one('cgs.fulfillment.payee', tracking=True, required=True)

    name = fields.Char(compute='_compute_disbursement_name')

    order_line_id = fields.Many2one(related='fulfillment_workflow_id.order_line_id', store=True)

    item_number = fields.Char(related='fulfillment_workflow_id.item_number', store=True)

    account_id = fields.Many2one(related='fulfillment_workflow_id.account_id', store=True)

    order_id = fields.Many2one(related='fulfillment_workflow_id.order_id', store=True)

    entity_id = fields.Many2one(related='order_id.entity_id', store=True)

    product_template_id = fields.Many2one(related='order_line_id.product_template_id', store=True)

    jurisdiction_name = fields.Char(related='fulfillment_workflow_id.jurisdiction_name', store=True)

    fulfillment_status = fields.Selection(related='fulfillment_workflow_id.status', store=True)

    @api.depends('payee_id', 'payee_id.name', 'amount')
    def _compute_disbursement_name(self):
        for record in self:
            record.name = f'{record.payee_id.name}: ${record.amount:.2f}'










