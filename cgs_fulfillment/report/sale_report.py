
from odoo import models, fields
from ..models.cgs_fulfillment_workflow import STATUS_SELECTION


class SaleReport(models.Model):
    _inherit = "sale.report"

    user_id = fields.Many2one(string="Account Manager")

    fulfillment_workflow_id = fields.Many2one('cgs.fulfillment.workflow', string='Workflow')
    fulfillment_status = fields.Selection(STATUS_SELECTION)
    entity_id = fields.Many2one('cgs.entity')
    account_id = fields.Many2one('res.partner')

    actual_jurisdiction_id = fields.Many2one('product.attribute.value', string='Jurisdiction')
    actual_sub_jurisdiction_id = fields.Many2one('product.attribute.value', string='Sub Jurisdiction')
    actual_jurisdiction_type_id = fields.Many2one('product.attribute.value', string='Jurisdiction Type')
    actual_filing_speed_id = fields.Many2one('product.attribute.value', string='Filing Speed')
    currency_id = fields.Many2one('res.currency')
    service_fee = fields.Monetary()
    cost = fields.Monetary()
    expedite_cost = fields.Monetary()
    base_cost = fields.Monetary()
    profit = fields.Monetary()
    item_number = fields.Char()
    is_active_subscription = fields.Boolean()
    due_date = fields.Date()

    subscription_start_date = fields.Date(copy=False)
    subscription_end_date = fields.Date(copy=False)

    search_term_id = fields.Many2one("search.term")
    search_term = fields.Char(related="search_term_id.name", readonly=False)
    search_reference = fields.Char(related="search_term_id.search_term_info_id.name", readonly=False)
    search_timeframe = fields.Selection(related="search_term_id.search_term_info_id.timeframe", readonly=False)
    search_from_date = fields.Date(related="search_term_id.search_term_info_id.ucc_regarding_from_date", readonly=False)
    search_through_date = fields.Date(related="search_term_id.search_term_info_id.ucc_regarding_through_date", readonly=False)
    search_result = fields.Char(related="search_term_id.search_term_info_id.ucc_regarding_result", readonly=False)
    search_copies = fields.Selection(related="search_term_id.search_term_info_id.copies", readonly=False)

    def _group_by_sale(self, groupby=''):
        res = super()._group_by_sale(groupby)
        res += """, l.fulfillment_workflow_id, l.fulfillment_status, l.entity_id
        , l.account_id, l.actual_jurisdiction_id, l.actual_sub_jurisdiction_id
        , l.actual_jurisdiction_type_id, l.actual_filing_speed_id, l.currency_id
        , l.service_fee, l.cost, l.expedite_cost, l.base_cost, l.profit, l.item_number
        , l.is_active_subscription, l.due_date, l.subscription_start_date
        , l.subscription_end_date, l.search_term_id"""
        return res

    def _select_additional_fields(self, fields):
        fields['fulfillment_workflow_id'] = ", l.fulfillment_workflow_id as fulfillment_workflow_id"
        fields['fulfillment_status'] = ", l.fulfillment_status as fulfillment_status"
        fields['entity_id'] = ", l.entity_id as entity_id"
        fields['account_id'] = ", l.account_id as account_id"
        fields['fulfillment_workflow_id'] = ", l.fulfillment_workflow_id as fulfillment_workflow_id"
        fields['actual_jurisdiction_id'] = ", l.actual_jurisdiction_id as actual_jurisdiction_id"
        fields['actual_sub_jurisdiction_id'] = ", l.actual_sub_jurisdiction_id as actual_sub_jurisdiction_id"
        fields['actual_jurisdiction_type_id'] = ", l.actual_jurisdiction_type_id as actual_jurisdiction_type_id"
        fields['actual_filing_speed_id'] = ", l.actual_filing_speed_id as actual_filing_speed_id"
        fields['currency_id'] = ", l.currency_id as currency_id"
        fields['service_fee'] = ", l.service_fee as service_fee"
        fields['cost'] = ", l.cost as cost"
        fields['expedite_cost'] = ", l.expedite_cost as expedite_cost"
        fields['base_cost'] = ", l.base_cost as base_cost"
        fields['profit'] = ", l.profit as profit"
        fields['item_number'] = ", l.item_number as item_number"
        fields['is_active_subscription'] = ", l.is_active_subscription as is_active_subscription"
        fields['due_date'] = ", l.due_date as due_date"
        fields['subscription_start_date'] = ", l.subscription_start_date as subscription_start_date"
        fields['subscription_end_date'] = ", l.subscription_end_date as subscription_end_date"
        fields['search_term_id'] = ", l.search_term_id as search_term_id"
        return super()._select_additional_fields(fields)
