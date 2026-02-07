import logging

from odoo.tests import TransactionCase
from odoo.tests.common import tagged

_logger = logging.getLogger(__name__)

@tagged('AUTO_FILE')
class TestFilingService(TransactionCase):

    def test_main(self):
        # pass
        _logger.info("\n\n\nStarting Test")
        model = self.env['cgs.filing.service'].create({})
        model._filing_results()
        # model = self.env['cgs.auto.renewal'].create({})
        #
        # # model._convert_renewal_quotes(2)
        #
        # model._create_imported_renewal_quotes(['Corp'], 'john.kraus@corpcreations.com', 'DE', '2022-10-01',
        #                                       '2023-03-01', 5, False)
        #
        _logger.info("Ending Test\n\n\n")
