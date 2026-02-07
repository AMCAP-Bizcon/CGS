from odoo.tests.common import TransactionCase, tagged
from unittest.mock import patch, MagicMock
import requests


@tagged('CGS', 'FULFILLMENT_VIEW_ERROR_SCREENSHOT')
class TestCgsFulfillmentBase(TransactionCase):

    def setUp(self):
        super(TestCgsFulfillmentBase, self).setUp()

        self.partner = self.env['res.partner'].create({'email': 'test@example.com', 'name': 'test'})

        self.order = self.env['sale.order'].create({
            'partner_id': self.partner.id,
            'ordered_for_id': self.partner.id
        })

        self.parent = self.env['cgs.fulfillment.workflow'].create({
            'order_id': self.order.id,
        })

        self.record = self.env['cgs.fulfillment.unit'].create({'parent_id': self.parent.id})

    @patch('requests.post')
    @patch('odoo.addons.cgs_autograph_integration.models.config_params.ResConfSetting')
    def test_action_open_error_screenshot_success(self, mock_res_config, mock_post):
        """Test the method when the API call is successful."""
        mock_settings = MagicMock()
        mock_settings.cgs_autograph_integration_base_url = 'http://example.com'
        mock_settings.cgs_autograph_integration_api_key = 'test_api_key'
        mock_res_config.sudo().return_value = mock_settings

        mock_response = MagicMock()
        mock_response.json.return_value = {
            "success": True,
            "data": {
                "errorSSPresignedUrl": "http://example.com/error_screenshot.png"
            }
        }
        mock_post.return_value = mock_response

        result = self.record.action_open_error_screenshot()

        self.assertEqual(result['type'], 'ir.actions.act_url')
        self.assertEqual(result['url'], 'http://example.com/error_screenshot.png')
        self.assertEqual(result['target'], 'new')

    @patch('requests.post')
    @patch('odoo.addons.cgs_autograph_integration.models.config_params.ResConfSetting')
    def test_action_open_error_screenshot_fail(self, mock_res_config, mock_post):
        """Test the method when the API call is failure."""
        mock_settings = MagicMock()
        mock_settings.cgs_autograph_integration_base_url = 'http://example.com'
        mock_settings.cgs_autograph_integration_api_key = 'test_api_key'
        mock_res_config.sudo().return_value = mock_settings

        mock_response = MagicMock()
        mock_response.json.return_value = {
            "success": False,
            "data": {
                "errorSSPresignedUrl": ""
            }
        }
        mock_post.return_value = mock_response

        result = self.record.action_open_error_screenshot()

        self.assertEqual(result['type'], 'ir.actions.act_url')
        self.assertEqual(result['url'], '/404')
        self.assertEqual(result['target'], 'new')

    @patch('requests.post')
    @patch('odoo.addons.cgs_autograph_integration.models.config_params.ResConfSetting')
    def test_action_open_error_screenshot_exception(self, mock_res_config, mock_post):
        """Test the method when the API call is exception."""
        mock_settings = MagicMock()
        mock_settings.cgs_autograph_integration_base_url = 'http://example.com'
        mock_settings.cgs_autograph_integration_api_key = 'test_api_key'
        mock_res_config.sudo().return_value = mock_settings

        mock_post.side_effect = requests.exceptions.RequestException("API Error")

        result = self.record.action_open_error_screenshot()

        self.assertEqual(result['type'], 'ir.actions.act_url')
        self.assertEqual(result['url'], '/404')
        self.assertEqual(result['target'], 'new')
