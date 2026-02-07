import json
import logging
import boto3
from odoo import models
from odoo.addons.cgs_gems_integration.const import (ENTITY_API_STATUS_UPDATED_FROM_GEMS, ENTITY_API_STATUS_RECEIVED_FROM_GEMS, ORDER_API_STATUS_PENDING_ENTITY_ID_ASSIGNMENT,
                                                    ENTITY_API_STATUS_DISABLED_FOR_GEMS_SYNC, ORDER_API_STATUS_PENDING_SYNC_TO_GEMS)
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)

class CgsGemsService(models.Model):
    _name = 'cgs.gems.service'
    _description = 'Model to provide scheduled processes and actions related to receive gems message'

    def _process_message_from_gems(self):
        messages =  self._get_message_from_queue()
        _logger.info(f'Received {len(messages)} partner api messages')
        if messages:
            for message in messages:
                try:
                    self._update_gems_ids(message)
                    self.delete_message_from_queue(message['ReceiptHandle'])
                    self.env.cr.commit()
                except Exception as e:
                    message['errorMessage'] = str(e)
                    self._publish_message_to_dead_letter_queue(message)
                    self.delete_message_from_queue(message['ReceiptHandle'])

                    _logger.error(f'Unable to processes gems message {message}', e)
        _logger.info('Gems process complete')

    def _update_gems_ids(self, message):
        data = json.loads(message["Body"])
        entity_id = data.get('galaxy_entity_id')
        state_file_number = data.get('state_file_number', '')
        jurisdiction = data.get('jurisdiction', '')

        entity = None
        if entity_id:
            entity = self.env['cgs.entity'].browse(int(entity_id))

        if entity:
            if entity.is_gems_enabled:
                gems_entity_id = data.get('gems_entity_id')
                if not gems_entity_id:
                    raise ValidationError("GEMS Entity Id missing from payload")
                entity.write({
                    "gems_entity_id": gems_entity_id,
                    "gems_entity_api_status": ENTITY_API_STATUS_UPDATED_FROM_GEMS[0]
                })
                _logger.info(
                    f'GEMS Entity ID updated for {data.get("galaxy_account_id", "")} for entity {data.get("galaxy_entity_id", "")}.')


            elif entity.is_gems_entity_enabled:
                entity.write({
                    "gems_entity_api_status": ENTITY_API_STATUS_RECEIVED_FROM_GEMS[0]
                })
                message['errorMessage'] = f'{data.get("galaxy_account_id", "")} for entity {data.get("galaxy_entity_id", "")} is not enabled. After the Account is enabled, select order(s) and start resync process'
                self._publish_message_to_dead_letter_queue(message)
                _logger.error(f'{data.get("galaxy_account_id", "")} for entity {data.get("galaxy_entity_id", "")} is not enabled. After the Account is enabled, select order(s) and start resync process')

            else:
                _logger.error(
                    f'{data.get("entity_name", "")} {data.get("entity_type", "")} {jurisdiction}-{state_file_number} entity not enabled for sync.')
                raise ValidationError("Entity not enabled for sync")
        else:
            _logger.error(f'{data.get("entity_name", "")} {data.get("entity_type", "")} {jurisdiction}-{state_file_number} was not found')
            raise ValidationError("Entity not found")

    def _get_message_from_queue(self):
        config = self.env['ir.config_parameter'].sudo()
        aws_region = config.get_param('cgs_gems_integration.aws_region')
        endpoint = config.get_param('cgs_gems_integration.receive_endpoint')

        max_messages = config.get_param('cgs.cgs_config_gems_queue_max_message_process')

        sqs = boto3.client('sqs', region_name=aws_region)
        response = sqs.receive_message(QueueUrl=endpoint, MaxNumberOfMessages=int(max_messages) if max_messages else 1)
        return response.get('Messages', [])

    def delete_message_from_queue(self, receipt_handle):
        config = self.env['ir.config_parameter'].sudo()
        aws_region = config.get_param('cgs_gems_integration.aws_region')
        endpoint = config.get_param('cgs_gems_integration.receive_endpoint')

        sqs = boto3.client('sqs', region_name=aws_region)
        sqs.delete_message(
            QueueUrl=endpoint,
            ReceiptHandle=receipt_handle
        )

    def _publish_message_to_dead_letter_queue(self, message):
        config = self.env['ir.config_parameter'].sudo()
        aws_region = config.get_param('cgs_gems_integration.aws_region')
        endpoint = config.get_param('cgs_gems_integration.dead_letter_queue_endpoint')

        sns = boto3.client('sns', region_name=aws_region)
        res = sns.publish(
            TargetArn=endpoint,
            Message=json.dumps({'default': json.dumps(message)}),
            MessageStructure='json'
        )
        _logger.info("Message sent to dead letter queue: %s", res)


