from unittest.mock import patch

from odoo.tests import TransactionCase
from odoo.tests.common import tagged


@tagged("PUBLISH")
class TestPublish(TransactionCase):

    def setUp(self):
        super().setUp()
        # Ensure the endpoint is configured.
        self.env["ir.config_parameter"].sudo().set_param(
            "cgs_gems_integration.publish_endpoint", "test_endoint"
        )
        # Get a fulfillment to test.
        self.fulfillment_unit = self.env["cgs.fulfillment.unit"].browse(127529)
        self.fulfillment_unit.account_id.is_gems_enabled = True
        self.fulfillment_unit.entity_id.is_gems_enabled = True

    def test_entity_creation(self):
        mock_response = {
            "MessageId": "12345",
            "ResponseMetadata": {"RequestId": "abcde", "HTTPStatusCode": 200},
        }

        # Patch the boto3 client and its publish method
        with patch("boto3.client") as mock_boto_client:
            # Mock the SNS client
            mock_sns_client = mock_boto_client.return_value
            mock_sns_client.publish.return_value = mock_response

            # Call the method to test
            self.fulfillment_unit.set_complete()

            #Assertions
            mock_boto_client.assert_called_once_with("sns")
            mock_sns_client.publish.assert_called_once()
