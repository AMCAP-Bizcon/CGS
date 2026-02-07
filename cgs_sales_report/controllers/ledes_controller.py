from odoo import http
from odoo.http import request


class LedesController(http.Controller):

    @http.route('/report/account_move/export_ledes_csv', auth="user", type="http", methods=['GET'])
    def export_ledes_csv(self):
        ids_param = request.httprequest.args.get('ids', '')
        active_ids = [int(x) for x in ids_param.split(",") if x.strip().isdigit()]
        move_ids = request.env['account.move'].search([('id', 'in', active_ids)])
        if len(move_ids) == 0:
            return request.not_found()
        ledes_csv_content = move_ids.generate_ledes_report_psv()
        return request.make_response(
            ledes_csv_content,
            headers=[
                ('Content-Type', 'text/csv'),
                ('Content-Disposition', 'attachment; filename="LEDES_Report.csv"'),
            ]
        )
