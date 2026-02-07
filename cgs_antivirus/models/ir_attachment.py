import logging
import os
from io import BytesIO

import base64
import clamd
import requests

from odoo import models, api
from odoo.exceptions import ValidationError, UserError
from odoo import osv

_logger = logging.getLogger(__name__)


class IrAttachment(models.Model):

    _inherit = "ir.attachment"

    class VirusFoundException(Exception):
        pass

    @api.model_create_multi
    def create(self, vals_list):

        # To disable antivirus, create an env var called 'DISABLE_ANTIVIRUS' and set it to 'true'.
        antivirus_enabled = os.getenv('ANTIVIRUS_ENABLED', default='True').lower() == 'true'

        hostname = self._get_antivirus_container_hostname()

        _logger.info("HOSTNAME: %s", hostname)

        if antivirus_enabled:
            cd = clamd.ClamdNetworkSocket(host=hostname, port=3310)
            _logger.info("clamd network socket created")
            _logger.info("Scanning file(s). ClamAV version: %s", cd.version())
            for item in vals_list:
                try:
                    datas = item.get('datas')
                    if datas:
                        base64data = base64.b64decode(datas)
                        response = cd.instream(BytesIO(base64data))
                        response_details = response['stream']
                        if response_details[0] == "OK":
                            _logger.info("Succesful scan of file: %s", item['name'])
                            pass
                        else:
                            raise IrAttachment.VirusFoundException('Virus "%s" found in file: %s' % (response_details[1], item['name']))
                except IrAttachment.VirusFoundException as v_exception:
                    _logger.info("%s", v_exception)
                    raise UserError(str(v_exception))
                except Exception as e:
                    _logger.error(f"Error scanning file: {e}")
                    raise ValidationError('Unable to scan file: %s' % item['name'])

        return super(IrAttachment, self).create(vals_list)

    def _get_antivirus_container_hostname(self):

        local_docker = os.getenv('LOCAL_DOCKER', default='False').lower() == 'true'
        internal_load_balancer_host = os.getenv("INTERNAL_LOAD_BALANCER_HOST")

        hostname = ""

        if internal_load_balancer_host:
            hostname = internal_load_balancer_host
        elif local_docker:
            hostname = "antivirus"
        else:
            hostname = '127.0.0.1'

        return hostname