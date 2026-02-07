import requests
from odoo import models, fields, api, _
from odoo.addons.cgs_autograph_integration.const import API_URLS, STATUSES_MAPPING, RESUBMIT_LABEL_MAPPING, SHOW_RESUBMIT_STATUSES


class CgsFulfillmentBase(models.AbstractModel):
    _inherit = 'cgs.fulfillment.base'

    is_error_screenshot_present = fields.Boolean(related='parent_id.is_error_screenshot_present')
    bot_status = fields.Char(related='parent_id.bot_status')
    evidence_status = fields.Char(related='parent_id.evidence_status')
    resubmit_button_label = fields.Char(related='parent_id.resubmit_button_label')

    def _compute_show_resubmit(self):
        super(CgsFulfillmentBase, self)._compute_show_resubmit()
        for record in self:
            if record.bot_status not in SHOW_RESUBMIT_STATUSES:
                record.show_resubmit = False

    def action_open_error_screenshot(self):
        try:
            config = self.env['ir.config_parameter'].sudo()
            url = config.get_param('cgs_autograph_integration.base_url') + API_URLS['ERROR_SCREENSHOT']
            headers = {'Content-Type': 'application/json',
                       'Authorization': 'Bearer ' + config.get_param('cgs_autograph_integration.api_key')}
            payload = {
                'fulfillmentId': self.parent_id.id,
                'sourceOrderId': self.order_id.name
            }
            response = requests.post(url, headers=headers, json=payload)
            data = response.json()
            if data.get("success"):
                data = data.get("data")
                return {
                    'type': 'ir.actions.act_url',
                    'url': data.get('errorSSPresignedUrl'),
                    'target': 'new',
                }
            else:
                return {
                    'type': 'ir.actions.act_url',
                    'url': "/404",
                    'target': 'new',
                }
        except Exception as e:
            return {
                'type': 'ir.actions.act_url',
                'url': "/404",
                'target': 'new',
            }
