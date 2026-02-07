from datetime import datetime
import hashlib
import urllib.parse
from odoo import models, fields, api, exceptions
from odoo.addons.cgs_gems_integration.const import (GEMS_ENTITY_API_STATUSES, ENTITY_API_STATUS_ENABLED_FOR_GEMS_SYNC,ENTITY_API_STATUS_SENT_TO_GEMS_MANUALLY,ENTITY_API_STATUS_SENT_TO_GEMS,
                                                    ENTITY_API_STATUS_DISABLED_FOR_GEMS_SYNC, ORDER_API_STATUS_PENDING_ENTITY_ID_ASSIGNMENT, ORDER_API_STATUS_PENDING_SYNC_TO_GEMS)


class Entity(models.Model):
    _inherit = 'cgs.entity'

    is_gems_account_enabled = fields.Boolean(related='account_id.is_gems_enabled')
    gems_entity_id = fields.Char(string='GEMS Entity ID', tracking=True)
    gems_entity_api_status = fields.Selection(GEMS_ENTITY_API_STATUSES, string='Entity GEMS Assignment Status', tracking=True)
    legacy_id = fields.Char(string="Legacy ID")
    is_gems_entity_enabled = fields.Boolean(compute='_compute_gems_entity_enabled')
    is_gems_enabled = fields.Boolean(compute='_compute_gems_enabled')
    gems_date_sent = fields.Datetime(string="Date Sent to GEMS")
    show_governance_report = fields.Boolean(compute='_compute_show_governance_report')


    @api.depends('gems_entity_api_status')
    def _compute_gems_entity_enabled(self):
        for record in self:
            record.is_gems_entity_enabled = record.gems_entity_api_status != ENTITY_API_STATUS_DISABLED_FOR_GEMS_SYNC[0]

    @api.depends('gems_entity_api_status', 'is_gems_account_enabled')
    def _compute_gems_enabled(self):
        for record in self:
            record.is_gems_enabled = record.is_gems_account_enabled and record.is_gems_entity_enabled

    def _default_entity_api_status(self):
        if self.is_gems_account_enabled:
            return ENTITY_API_STATUS_ENABLED_FOR_GEMS_SYNC[0]
        return ENTITY_API_STATUS_DISABLED_FOR_GEMS_SYNC[0]

    def write(self, vals):
        res = super(Entity, self).write(vals)
        if res:
            if vals.get('gems_entity_id'):
                self._handle_order_event()
        return res

    @api.model_create_multi
    def create(self, vals_list):
        res = super().create(vals_list)
        for record in res:
            record.write({'gems_entity_api_status': record._default_entity_api_status()})

        to_sync = res.filtered('gems_entity_id')
        if to_sync:
            to_sync._handle_order_event()

        return res

    def _handle_order_event(self):
        orders = self.env['sale.order'].search(
            [('entity_id', 'in', self.ids), ('gems_order_api_status', '=', ORDER_API_STATUS_PENDING_ENTITY_ID_ASSIGNMENT[0]), ('state', 'in', ['sale', 'done', 'cancel'])])

        if not orders:
            return False

        orders._handle_event()
        workflows = orders.order_line.fulfillment_workflow_id
        workflows._handle_ar_event()

    def _has_ar_subscription(self, jurisdiction=None, gems_ar=False):
        return bool(self._active_ar_subscriptions(jurisdiction, gems_ar))

    def _active_ar_subscriptions(self, jurisdiction, gems_ar=False):
        ar_product_tag = self.env.ref('cgs.ar_product') if not gems_ar else self.env.ref('cgs.gems_ar_sync')
        if not jurisdiction:
            jurisdiction = self.domestic_jurisdiction_id

        return self.subscription_ids.filtered(lambda subs: subs.is_active_subscription
                                                                and ar_product_tag in subs.product_template_id.tag_ids
                                                                and subs.fulfillment_workflow_id.entity_unit_id.status in [
                                                                    'pending', 'active']
                                                                and subs.fulfillment_workflow_id.entity_unit_id.jurisdiction_id == jurisdiction)

    def _compute_show_governance_report(self):
        config = self.env['ir.config_parameter'].sudo()
        gems_governance_report_url = config.get_param('cgs_gems_integration.governance_report_url')
        for record in self:
            record.show_governance_report = (gems_governance_report_url and record.account_id.gems_account_id
                                             and record.gems_entity_id)

    def _get_gems_governance_report_url(self):
        self.ensure_one()
        if not self.show_governance_report:
            return ''
        entity_name = self.name
        jurisdiction = self.domestic_jurisdiction_id.name or ""
        now = datetime.now()
        date_time = now.strftime('%-m/%-d/%Y %-I:%M:%S %p')
        raw_token = f"{entity_name}-{jurisdiction}-{date_time}"
        galaxy_token = hashlib.md5(raw_token.encode('utf-8')).hexdigest()
        params = {
            'gemsAccountId': self.account_id.gems_account_id,
            'gemsEntityId': self.gems_entity_id,
            'entityName': entity_name,
            'jurisdiction': jurisdiction,
            'dateTime': date_time,
            'galaxyToken': galaxy_token
        }
        query_string = urllib.parse.urlencode(params)
        config = self.env['ir.config_parameter'].sudo()
        base_url = config.get_param('cgs_gems_integration.governance_report_url')
        url = f"{base_url}?{query_string}"
        return url

    def action_gems_governance_report(self):
        governance_report_url = self._get_gems_governance_report_url()
        if governance_report_url:
            return {
                "type": "ir.actions.act_url",
                "target": "new",
                "url": governance_report_url,
            }
