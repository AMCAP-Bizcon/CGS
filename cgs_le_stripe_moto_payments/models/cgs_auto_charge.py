from odoo import models
from odoo.exceptions import ValidationError


class CgsAutoCharge(models.TransientModel):
    _inherit = "cgs.auto.charge"
    _description = "Auto Charge implementation using moto stripe plugin"

    def _pay_quote(self, payment_token):
        if self.order_id.state not in ['draft', 'sent']:
            raise ValidationError(
                'Unable to process payment for quote: %s.  Auto charge should not be used for confirmed order, '
                'only quotes', self.order_id)

        order = self.order_id

        paid_amount = 0
        if order.transaction_ids:
            for transaction in order.transaction_ids:
                if transaction.state == 'done':
                    paid_amount += transaction.amount

        remaining_amount = order.amount_total - paid_amount

        if remaining_amount <= 0:
            return True

        stripe_vals = {'le_amount': remaining_amount, 'le_partner_id': order.partner_id.id,
                       'le_street': order.partner_id.street, 'le_postcode': order.partner_id.zip,
                       'le_manual_name_on_card': order.partner_id.name, 'le_email': order.partner_id.email,
                       'le_mobile': order.partner_id.mobile, 'le_sale_id': order.id,
                       'currency_id': order.currency_id.id,
                       'le_description': order.name, 'le_form_validated': True, 'le_use_existing_card': True}

        stripe_payment = self.env['payment.stripe'].create(stripe_vals)

        if order.partner_id.company_type == 'person':
            stripe_payment['le_partner_id'] = order.partner_id.id
            stripe_payment.le_partner_state = 'person'

        stripe_payment.le_existing_card_token = payment_token

        success = stripe_payment.start_card_payment(False)

        if success:
            stripe_payment.log_transaction()
            success = stripe_payment.create_payment()
            if success:
                stripe_payment.le_transaction_id._finalize_post_processing()

        return success
