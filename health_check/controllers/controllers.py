import logging
import odoo
from odoo.http import route


_logger = logging.getLogger(__name__)


class HealthCheck(odoo.http.Controller):
    @route('/healthcheck', type='http', auth='none', methods=['GET'], save_session=False)
    def handler(self):
        _logger.info("Health check success")
        return 'Success'
