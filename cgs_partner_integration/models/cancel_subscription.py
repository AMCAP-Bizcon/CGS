import logging
import boto3
import json
from datetime import datetime
from odoo import models, fields, api, registry
from odoo.addons.cgs.const import PRODUCT_NAME_AR_OPT_IN, PRODUCT_NAME_RA, CANCEL_SUBSCRIPTION_SUCCESS, \
    CANCEL_SUBSCRIPTION_NOT_FOUND, CANCEL_SUBSCRIPTION_ERROR, CANCEL_SUBSCRIPTION_MULTIPLE, \
    SUBSCRIPTION_DISABLED, CANCEL_SUBSCRIPTION_DELAYED, ALREADY_CANCELED_SUBSCRIPTION, PRODUCT_NAME_AR_RENEWAL, \
    PRODUCT_NAME_RA_RENEWAL
from odoo.addons.cgs_partner_integration.const import SOURCE, DETAIL_TYPE, STATES

_logger = logging.getLogger(__name__)


class CancelSubscription(models.Model):
    _name = "cancel.subscription"
    _description = "Cancel Subscription"

    def _get_json_data(self, data):
        return json.loads(data)

    def _get_string_data(self, data):
        return json.dumps(data, indent=4)

    @api.model
    def _cancel_subscription(self, company_id):
        _logger.info('Fetching data for subscription cancellation')
        messages = self._get_subscription_messages()
        cr = registry(self._cr.dbname).cursor()
        try:
            if messages:
                for message in messages:
                    self._process_cancel_subscription_message(message, company_id)
                    self._delete_subscription_messages(handle=message['ReceiptHandle'])
                    _logger.info('Deleted message from Queue')
                    cr.commit()
        except Exception as e:
            cr.rollback()
            _logger.info(f'exception cancelling subscription - {e}')
        finally:
            cr.close()

    def _process_cancel_subscription_message(self, message, company_id):
        data = self._get_json_data(data=message["Body"])
        if data:
            partner_id = data.get('partnerId', None)
            subscription_id = data.get('subscriptionId', None)
            state_file_number = data.get('stateFileNumber', None)
            jurisdiction = data.get('jurisdiction', None)
            subscription_name = data.get('subscriptionName', None)
            subscription = self._get_subscription(partner_id=partner_id,
                                                  subscription_id=subscription_id,
                                                  state_file_number=state_file_number,
                                                  jurisdiction=jurisdiction,
                                                  subscription_name=subscription_name)

            data['businessUnit'] = self.env['res.company'].search([('id', '=', company_id)]).business_unit

            if not subscription:
                data = self.send_to_event_bridge(data, request_status='Failure', status_code=404,
                                                 status_message=CANCEL_SUBSCRIPTION_NOT_FOUND, message=message)
                _logger.error(
                    f"{CANCEL_SUBSCRIPTION_NOT_FOUND} \nFollowing is subscription data and status:\n{self._get_string_data(data)}")

            elif (len(subscription) == 1
                  and (subscription.product_template_id  in [
                        self.env.ref(PRODUCT_NAME_AR_OPT_IN),
                        self.env.ref(PRODUCT_NAME_RA),
                        self.env.ref(PRODUCT_NAME_AR_RENEWAL),
                        self.env.ref(PRODUCT_NAME_RA_RENEWAL)
                    ])):
                cancel_subscription = True
                # Find and cancel unpaid renewals if any
                product_name = subscription.product_template_id.name
                domain = [
                    ('order_id.state', 'in', ['draft', 'sent', 'sale']),
                    ('entity_id', '=', subscription.entity_id.id),
                    ('jurisdiction_id.name', '=', subscription.jurisdiction_id.name),
                    ('product_template_id.name', '=', product_name),
                    ('product_template_id.subscription_type', '!=', 'none'),
                    ('order_id.create_date', '>', subscription.order_id.create_date),
                    ('product_uom_qty', '>', 0),
                ]

                further_renewals = self.env['sale.order.line'].search(domain)
                # Cancelling further renewals of the identified subscription
                for line in further_renewals:
                    cancel_subscription = cancel_subscription and line._check_payment_and_cancel()

                # If identified subscription is already canceled return appropriate message
                if subscription.order_id.state == 'cancel' or subscription.product_uom_qty == 0:
                    if not further_renewals or subscription.order_id.auto_convert:
                        self.send_to_event_bridge(data, request_status='Success', status_code=200,
                                                  status_message=ALREADY_CANCELED_SUBSCRIPTION, message=message)
                        _logger.info(ALREADY_CANCELED_SUBSCRIPTION)
                        return

                data['orderId'] = subscription.order_id.name
                if cancel_subscription and subscription.order_id.auto_convert:
                    # If the identified subscription is an auto-generated renewal, cancel that as well.
                    cancel_subscription = subscription._check_payment_and_cancel()

                if cancel_subscription:
                    subscription.sub_renewal_default = SUBSCRIPTION_DISABLED[0]
                    subscription.is_active_subscription = False
                    self.send_to_event_bridge(data, request_status='Success', status_code=200,
                                              status_message=CANCEL_SUBSCRIPTION_SUCCESS, message=message)
                    _logger.info(CANCEL_SUBSCRIPTION_SUCCESS)
                else:
                    subscription._send_subscription_cancel_delay_mail()
                    data = self.send_to_event_bridge(data, request_status='Delayed', status_code=202,
                                                     status_message=CANCEL_SUBSCRIPTION_DELAYED,
                                                     message=message)
                    _logger.error(
                        f"{CANCEL_SUBSCRIPTION_DELAYED} \nFollowing is subscription data and status:\n{self._get_string_data(data)}")

            elif len(subscription) > 1:
                data = self.send_to_event_bridge(data, request_status='Failure', status_code=409,
                                                 status_message=CANCEL_SUBSCRIPTION_MULTIPLE, message=message)
                _logger.error(
                    f"{CANCEL_SUBSCRIPTION_MULTIPLE} \nFollowing is subscription data and status:\n{self._get_string_data(data)}")

            else:
                data = self.send_to_event_bridge(data, request_status='Failure', status_code=400,
                                                 status_message=CANCEL_SUBSCRIPTION_ERROR, message=message)
                _logger.error(
                    f"{CANCEL_SUBSCRIPTION_ERROR} \nFollowing is subscription data and status:\n{self._get_string_data(data)}")

    def send_to_event_bridge(self, data, request_status, status_code, status_message, message):
        data['eventType'] = 'subscription'
        data['eventTimeStamp'] = datetime.now().strftime('%Y-%m-%dT%H:%M:%S.%fZ')
        data['RequestStatus'] = request_status
        data['StatusCode'] = status_code
        data['Message'] = status_message
        self._send_to_event_bridge(subscription_data=data, message=message)
        return data

    def _get_subscription(self, partner_id=False, subscription_id=False, state_file_number=False,
                          jurisdiction=False, subscription_name=False):

        domain = [('account_id.parent_id.number', '=', partner_id)]

        if subscription_id:
            domain += [('item_number', '=', subscription_id)]
            return self.env['sale.order.line'].search(domain)
        elif state_file_number and jurisdiction and subscription_name:
            domain += [
                ('jurisdiction_id.name', '=', STATES[jurisdiction]),
                ('fulfillment_workflow_id.entity_unit_id.state_file_number', '=', state_file_number),
            ]
            if subscription_name == 'AR':
                domain += [('product_template_id', 'in', [self.env.ref(PRODUCT_NAME_AR_OPT_IN).id, self.env.ref(PRODUCT_NAME_AR_RENEWAL).id])]
            elif subscription_name == 'RA':
                domain += [('product_template_id', 'in', [self.env.ref(PRODUCT_NAME_RA).id, self.env.ref(PRODUCT_NAME_RA_RENEWAL).id])]
            # Adding an order by and limit 1 to fetch the last subscription
            # TODO: if there are multiple units that share same SFN and jurisdiction, the result might not be accurate.
            return self.env['sale.order.line'].search(domain, order='subscription_end_date DESC', limit=1)
        else:
            _logger.info('Not enough parameters to find subscription uniquely.')
            return False

    def _get_subscription_messages(self):
        config = self.env['ir.config_parameter'].sudo()
        aws_region = config.get_param('cgs_autograph_integration.autograph_aws_region')
        sqs = boto3.client('sqs', region_name=aws_region)
        queue_url = config.get_param('cgs_autograph_integration.partner_subscription_cancel_queue_url')
        response = sqs.receive_message(QueueUrl=queue_url, MaxNumberOfMessages=10)
        return response.get('Messages', [])

    def _delete_subscription_messages(self, handle):
        config = self.env['ir.config_parameter'].sudo()
        aws_region = config.get_param('cgs_autograph_integration.autograph_aws_region')
        sqs = boto3.client('sqs', region_name=aws_region)
        queue_url = config.get_param('cgs_autograph_integration.partner_subscription_cancel_queue_url')
        sqs.delete_message(
            QueueUrl=queue_url,
            ReceiptHandle=handle
        )

    def _dlq_cancel_subscription(self, message):
        config = self.env['ir.config_parameter'].sudo()
        aws_region = config.get_param('cgs_autograph_integration.dead_letter_queue_for_fulfillment_message_sns_region')
        sns = boto3.client('sns', region_name=aws_region)
        sns_arn = config.get_param('cgs_autograph_integration.dead_letter_queue_for_fulfillment_message_sns_arn')
        res = sns.publish(
            TargetArn=sns_arn,
            Message=json.dumps({'default': json.dumps(message)}),
            MessageStructure='json'
        )
        _logger.info("Message sent to dead letter queue: %s", res)

    def _send_to_event_bridge(self, subscription_data, message):
        config = self.env['ir.config_parameter'].sudo()
        event_bridge_endpoint_id = config.get_param('cgs_autograph_integration.event_bridge_endpoint_id')
        event_bridge_region_name = config.get_param('cgs_autograph_integration.event_bridge_region_name')
        client = boto3.client('events', region_name=event_bridge_region_name)
        try:
            response = client.put_events(
                Entries=[
                    {
                        'Detail': json.dumps(subscription_data),
                        'Source': SOURCE,
                        'DetailType': DETAIL_TYPE,
                        'EventBusName': event_bridge_endpoint_id
                    }
                ]
            )
            return response['ResponseMetadata']['HTTPStatusCode']
        except Exception as e:
            # Call the method to send the message to the dead letter queue
            self._dlq_cancel_subscription(message)
            self._delete_subscription_messages(message['ReceiptHandle'])
            _logger.error(f'Unable to processes subscription message', e)
