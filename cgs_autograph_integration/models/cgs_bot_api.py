import json

from odoo import api, fields, models, tools
import requests
from odoo.addons.cgs_autograph_integration.const import API_URLS
import logging

_logger = logging.getLogger(__name__)


class CgsBotApi(models.Model):
    _name = "cgs.bot.api"
    _inherit = "cgs.api.cache"
    _description = "Bot Status API"

    @api.model
    def get_status_from_api(self, keys=None) -> dict:
        headers, url = self.get_api_url_and_headers()
        params = {"keys": keys} if keys else {}

        try:
            _logger.info(f"Fetching bot status from API")
            response = requests.get(url, params=params, headers=headers)
            response.raise_for_status()
            api_data = response.json()
            services = api_data.get("data", {})

            data, evidence_status = self.process_services(services)
            data['EVIDENCE'] = evidence_status

            return {
                'bot_status': json.dumps(data)
            }
        except requests.exceptions.RequestException as e:
            _logger.exception(f"Error in fetching data from bot api, {e}")
            return {
                'bot_status': json.dumps({})
            }

    @tools.ormcache()
    def get_api_url_and_headers(self):
        config = self.env['ir.config_parameter'].sudo()
        url = config.get_param('cgs_autograph_integration.base_url') + API_URLS['BOT_STATUSES']
        headers = {'Content-Type': 'application/json',
                   'Authorization': 'Bearer ' + config.get_param('cgs_autograph_integration.api_key')}
        return headers, url

    def process_item_data(self, item, key, data_dict):
        jurisdiction = item.get('jurisdiction')
        entity_type = item.get('entityType')
        bot_status = item.get('botStatus')

        if jurisdiction and entity_type and bot_status:
            if key not in data_dict:
                data_dict[key] = {}
            if jurisdiction not in data_dict[key]:
                data_dict[key][jurisdiction] = {}
            data_dict[key][jurisdiction][entity_type] = bot_status

    def process_services(self, services):
        data = {}
        evidence_status = {}

        for key, value in services.items():
            if key == 'EVIDENCE':
                for service, val in value.items():
                    for item in val:
                        self.process_item_data(item, service, evidence_status)
            else:
                for item in value:
                    self.process_item_data(item, key, data)

        return data, evidence_status

    def get_values_from_api(self, keys=None):
        return self.get_status_from_api(keys=keys)
