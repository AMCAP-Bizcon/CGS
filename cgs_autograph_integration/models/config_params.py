from odoo import fields, models


class ResConfSetting(models.TransientModel):
   _inherit = "res.config.settings"

   queue_url = fields.Char('Queue URL', readonly=False, store=True, config_parameter='cgs_autograph_integration.queue_url')

   autograph_aws_region = fields.Char('Autograph AWS region', readonly=False, store=True, config_parameter='cgs_autograph_integration.autograph_aws_region')

   autograf_fulfillment_queue_url = fields.Char('Autograph Fulfillment Queue url', readonly=False, store=True, config_parameter='cgs_autograph_integration.autograf_fulfillment_queue_url')

   event_bridge_endpoint_id = fields.Char('Event Bridge Endpoint Id', readonly=False, store=True, config_parameter='cgs_autograph_integration.event_bridge_endpoint_id')

   event_bridge_region_name = fields.Char('Event Bridge Region', readonly=False, store=True, config_parameter='cgs_autograph_integration.event_bridge_region_name')

   create_order_exception_sns_arn = fields.Char('Create Order Exception SNS Arn', readonly=False, store=True, config_parameter='cgs_autograph_integration.create_order_exception_sns_arn')

   create_order_exception_sns_region = fields.Char('Create Order Exception SNS region', readonly=False, store=True, config_parameter='cgs_autograph_integration.create_order_exception_sns_region')

   update_order_queue_url = fields.Char('Update Order Queue URL', readonly=False, store=True, config_parameter='cgs_autograph_integration.update_order_queue_url')

   cancel_order_queue_url = fields.Char('Cancel Order Queue URL', readonly=False, store=True, config_parameter='cgs_autograph_integration.cancel_order_queue_url')

   evidence_s3_bucket = fields.Char('Evidence S3 Bucket', readonly=False, store=True, config_parameter='cgs_autograph_integration.evidence_s3_bucket')

   dead_letter_queue_for_fulfillment_message_sns_arn = fields.Char('Dead Letter Queue For Fulfillment Message SNS Arn', readonly=False, store=True, config_parameter='cgs_autograph_integration.dead_letter_queue_for_fulfillment_message_sns_arn')

   dead_letter_queue_for_fulfillment_message_sns_region = fields.Char('Dead Letter Queue For Fulfillment Message SNS Region', readonly=False, store=True, config_parameter='cgs_autograph_integration.dead_letter_queue_for_fulfillment_message_sns_region')

   partner_subscription_cancel_queue_url = fields.Char('Partner Subscription Cancel Queue url', readonly=False, store=True, config_parameter='cgs_autograph_integration.partner_subscription_cancel_queue_url')

   pdf_generate_queue_url = fields.Char('PDF generate Queue url', readonly=False, store=True, config_parameter='cgs_autograph_integration.pdf_generate_queue_url')

   base_url = fields.Char('Autograf Base url', readonly=False, store=True, config_parameter='cgs_autograph_integration.base_url')

   api_key = fields.Char('Autograf API key', readonly=False, store=True, config_parameter='cgs_autograph_integration.api_key')

   arc_base_url = fields.Char('ARC Base url', readonly=False, store=True,
                          config_parameter='cgs_autograph_integration.arc_base_url')
   arc_api_key = fields.Char('ARC API key', readonly=False, store=True,
                         config_parameter='cgs_autograph_integration.arc_api_key')
