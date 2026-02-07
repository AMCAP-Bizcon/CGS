import logging

import boto3

from odoo.exceptions import UserError
from .events import BaseEvent
from ..const import MESSAGE_GROUP_ID

_logger = logging.getLogger(__name__)


class BaseDriver:
    """Abstract class to provide common publishing config and methods"""

    @classmethod
    def publish(cls, event: BaseEvent, dryrun=False) -> dict:
        raise NotImplementedError()


class SNSDriver:

    @classmethod
    def publish(cls, event: BaseEvent, dryrun=False) -> dict:
        """
        Publishes messages outbound from Galaxy to GEMS SNS topic which will fan out to FIFO SQS subscriber
        :param: self
        :param: message The payload or message body in dictionary.  Should follow json schema agreed to by GEMS team
        :return: dict
        """
        sns = boto3.client("sns")
        publish_endpoint = cls._get_publish_endpoint(event.env)
        message_json = event.to_json()
        response = {"MessageId": "simulated"}
        if publish_endpoint:
            if not dryrun:
                response = sns.publish(
                    TopicArn=publish_endpoint,
                    Message=message_json,
                    MessageGroupId=MESSAGE_GROUP_ID,
                )
            _logger.info(
                f"[GEMS_AUDIT_LOG] Preparing to send "
                f"[{publish_endpoint}] with data [{event}]"
            )
            message_id = response["MessageId"]

            _logger.info(
                f"[GEMS_AUDIT_LOG] MessageID [{message_id}]] sent to "
                f"[{publish_endpoint}] with data [{event}]"
            )
        else:
            _logger.error(
                f"GEMS publish URL not configured.  Unable to publish {event}"
            )
            raise UserError(f"GEMS publish URL not configured.  Unable to publish {event}")

        return {"message_json": message_json, "response": response, "publish_endpoint": publish_endpoint}

    @classmethod
    def _get_publish_endpoint(cls, env):
        config = env["ir.config_parameter"].sudo()
        publish_endpoint = config.get_param("cgs_gems_integration.publish_endpoint")
        return publish_endpoint


DefaultDriver = SNSDriver
