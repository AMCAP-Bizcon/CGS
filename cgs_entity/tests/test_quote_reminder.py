import logging
import base64

from odoo.tests import TransactionCase
from odoo.tests.common import tagged

_logger = logging.getLogger(__name__)

@tagged('RENEWAL')
class TestQuoteReminder(TransactionCase):

    def test_main(self):
        pass
        # file = open("/Users/johndev/odoo-dev/custom-addons/results.csv", "rb")
        #
        # out = file.read()
        #
        # file.close()
        #
        # model = self.env['cgs.renewal.update'].create({'file_upload': base64.b64encode(out)})
        # print(model)
        # model.action_update_renewals()

        # _logger.info("\n\n\nStarting Test")
        # model = self.env['cgs.quote.reminder'].new({})
        #
        # model._send_quote_reminders([1, 2], renewal_only=True, batch_size=2)
        #
        # _logger.info("Ending Test\n\n\n")
