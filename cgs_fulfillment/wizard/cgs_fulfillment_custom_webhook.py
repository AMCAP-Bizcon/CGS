from odoo import fields, models

class CgsFulfillmentWebhookSend(models.TransientModel):
    _name = 'cgs.fulfillment.custom.webhook'
    _description = 'Open Custom Webhook Options'

    webhook_option = fields.Many2one('cgs.fulfillment.webhook.option', string='Webhook Options')

    def action_send_webhook(self):
        fulfillment_id = self.env.context.get('fulfillment_workflow_id')
        fulfillment = self.env['cgs.fulfillment.workflow'].search([('id', '=', fulfillment_id)])
        status = self.webhook_option.status
        if status == 'waiting_for_client':
            fulfillment.send_notification_to_partner(event='exception')
        elif status == 'ready':
            fulfillment.send_notification_to_partner(event='order-confirmed')
        else:
            fulfillment._get_subtask()._webhook_conditions(status, fulfillment, fulfillment.automation_status)
        fulfillment._get_subtask().message_post(body=f'Send Webhook clicked -> {self.webhook_option.name}')
