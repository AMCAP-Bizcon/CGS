import logging
from odoo.exceptions import UserError
from odoo.tests import TransactionCase

_logger = logging.getLogger(__name__)


class TestAutoCharge(TransactionCase):

    def _get_order(self, order_id):
        order = self.env['sale.order'].search([('name', '=', order_id)])
        return order

    def test_main(self):
        pass
        # Setup
        # order = self._get_order('WWO-22-0211')
        # order = self._get_order('WWO-22-0437')
        # self.env['ir.config_parameter'].create(
        #     {'key': 'cgs.cgs_config_ar_collector_api_url', 'value': 'https://dev-governance-collector-private-api.corporatecreations.cloud/governance-collector/api/filing'}
        # )
        # order_line_id = self.env['sale.order.line'].browse([2814])
        # self.env['cgs.collector'].create({})._send_ar_order(order_line_id)

        # auto_charge = self.env['cgs.auto.charge'].create({'order_id': order.id})
        #
        # token = auto_charge._get_default_payment_token()
        #
        # assert token
        #
        # b = auto_charge._pay_quote(token)
        #
        # assert b
        #
        # _logger.info("Payment Success = %s", b)
