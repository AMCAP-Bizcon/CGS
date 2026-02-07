# -*- coding: utf-8 -*-
import time
from odoo import api, models
from odoo.exceptions import UserError
from odoo.tools import groupby


class ReportCommissionsPdf(models.AbstractModel):
    _name = 'report.cgs_sales_report.report_commissions'
    _description = 'Commissions Report'

    def _get_partner_sale_lines(self, form):
        model = form.get('model', self.env.context.get('active_model'))
        docs = self.env[model].browse(form.get('ids', self.env.context.get('active_ids')))
        if not docs:
            raise UserError('Form content is missing, this report cannot be printed.')
        res = {}
        for (team, user, _), lines in groupby(docs, key=lambda line: (line.order_id.team_id, line.order_id.user_id, line.order_id.team_id.user_id==line.order_id.user_id)):
            if team not in res:
                res[team] = {
                    'team': team,
                    'team_lead': team.user_id,
                    'members': [],
                    'lead_commission': 0,
                    'total_commission': 0,
                    'commission': 0,
                    'lead_total_commission': 0,
                }
            team_data = res[team]
            if user==team.user_id:
                user_data = team_data
            else:
                user_data = {'user': user}
                team_data['members'].append(user_data)
            commission = sum(line.profit for line in lines) * team.property_salesman_commission_rate
            user_data['commission'] = commission
            team_data['total_commission'] += commission
            team_data['lead_commission'] += sum(line.profit for line in lines) * team.property_team_lead_commission_rate
        for team_data in res.values():
            if team_data['team_lead']:
                team_data['lead_total_commission'] = team_data['lead_commission'] + team_data['commission']
            else:
                team_data['lead_commission'] = 0
            team_data['members'] = sorted(team_data['members'], key=lambda r: r['commission'], reverse=True)
        return docs, sorted(res.values(), key=lambda r: r['total_commission'], reverse=True)

    @api.model
    def _get_report_values(self, docids, data=None):
        form = data.get('form', {})
        docs, lines = self._get_partner_sale_lines(form)
        return {
            'doc_ids': self.ids,
            'doc_model': self._name,
            'data': data['form'],
            'docs': docs,
            'time': time,
            'lines': lines,
        }
