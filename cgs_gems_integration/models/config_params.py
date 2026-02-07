from odoo import fields, models


class ResConfSetting(models.TransientModel):
    _inherit = "res.config.settings"

    publish_endpoint = fields.Char(string='GEMS Publish Endpoint', readonly=False, store=True,
                                   config_parameter='cgs_gems_integration.publish_endpoint')
    receive_endpoint = fields.Char(string='GEMS Receive Endpoint', readonly=False, store=True,
                                   config_parameter='cgs_gems_integration.receive_endpoint')
    dead_letter_queue_endpoint = fields.Char(string='GEMS Dead Letter Queue Endpoint', readonly=False, store=True,
                                   config_parameter='cgs_gems_integration.dead_letter_queue_endpoint')
    aws_region = fields.Char(string='GEMS AWS Region', readonly=False, store=True,
                                   config_parameter='cgs_gems_integration.aws_region')
    gems_governance_report_url = fields.Char(string='GEMS Governance Report URL', readonly=False, store=True,
                                             config_parameter='cgs_gems_integration.governance_report_url')
