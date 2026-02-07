from odoo import models

class KsDashboardNinjaBoard(models.Model):
    _inherit = 'ks_dashboard_ninja.board'

    def ks_fetch_item_data(self, rec, params={}):
        item = super().ks_fetch_item_data(rec, params)
        # Set the action title to the KPI’s label instead of the custom view name
        if item.get('ks_dashboard_item_type') == 'ks_kpi' and item.get('action'):
            kpi_name = item.get('name', '')
            item['action']['name'] = kpi_name
            item['action']['display_name'] = kpi_name
        return item