import base64
import csv
import io
from datetime import datetime, date

import xlsxwriter

from odoo import models, fields, exceptions


class AgedReceivableReportWizard(models.TransientModel):
    _name = 'aged.receivable.report.wizard'
    _description = "Print Receivable Detail"

    end_date = fields.Date(
        required=True,
        help="Date in which receivables where not paid."
    )
    sort = fields.Selection(
        [
            ("invoice_date asc", "Invoice Date ascending"),
            ("invoice_date desc", "Invoice Date descending"),
            ("partner_id asc", "Account ascending"),
            ("partner_id desc", "Account descending"),
            ("amount_total asc", "Invoice amount ascending"),
            ("amount_total desc", "Invoice amount descending"),
        ],
        required=True,
        default="invoice_date desc",
        help="The way report lines should be sorted.",
    )
    data_file = fields.Binary(readonly=True)

    @staticmethod
    def get_row_data(move_line, paid_date):
        return {
            "Invoice Number": move_line.move_id.display_name,
            "Invoice Date": move_line.move_id.invoice_date,
            "Account": move_line.move_id.partner_id.display_name,
            "Financial Account": move_line.account_id.display_name,
            "Label": move_line.name,
            "Debit": move_line.debit,
            "Credit": move_line.credit,
            "Paid Date": paid_date or ""
        }

    def get_lines(self):
        self.ensure_one()
        invoices = self.env["account.move"]
        # XXX: We need to use SQL Query to filter the invoices with its improve the
        # report performance, the ORM joins and sub queries make a really
        # low performance.

        # XXX: Even we use SQL Query we let ORM to handle the where clause, so we
        # ensure all ACL and Security rules are applied.
        _, where_clause, params = invoices._search([
            ("state", "=", "posted"),
            ("move_type", "in", invoices.get_sale_types()),
            ("invoice_date", "<=", self.end_date),
        ]).get_sql()
        query = f"""
        SELECT t.id AS id, MAX(t.date) as date
        FROM
        (SELECT account_move.id, MAX(ml3.date) AS date
        FROM account_move
            INNER JOIN account_move_line ml on account_move.id=ml.move_id
            INNER JOIN account_account a on a.id=ml.account_id
            INNER JOIN account_account_type t on t.id=a.user_type_id and t.type = 'receivable'
            LEFT JOIN account_partial_reconcile p2 on p2.debit_move_id=ml.id
            LEFT JOIN account_move_line ml3 on ml3.id=p2.credit_move_id
        WHERE {where_clause}
        GROUP by account_move.id
        UNION ALL
        SELECT account_move.id, MAX(ml2.date) AS date
        FROM account_move
            INNER JOIN account_move_line ml on account_move.id=ml.move_id
            INNER JOIN account_account a on a.id=ml.account_id
            INNER JOIN account_account_type t on t.id=a.user_type_id and t.type = 'receivable'
            LEFT JOIN account_partial_reconcile p on p.credit_move_id=ml.id
            LEFT JOIN account_move_line ml2 on ml2.id=p.debit_move_id
        WHERE {where_clause}
        GROUP by account_move.id) AS t
        GROUP by id
        """
        self.env.cr.execute(query, params + params)
        paid_dates = {r["id"]: r["date"] for r in self.env.cr.dictfetchall()}
        sort, reverse = self.sort.split(" ", 2)
        invoices = self.env["account.move"].browse([x for x in paid_dates.keys()])
        for record in invoices.sorted(sort, reverse=reverse == "desc"):
            paid_date = paid_dates[record.id]
            if not paid_date or paid_date > self.end_date:
                for line in record.invoice_line_ids:
                    if line.account_id:
                        yield line, paid_date

    def get_data(self):
        res = [
            self.get_row_data(line, paid_date)
            for line, paid_date in self.get_lines()
        ]
        if not res:
            raise exceptions.ValidationError("There aren't aged receivables for the selected date.")
        return res

    def write_csv_data(self):
        data = self.get_data()
        csv_buffer = io.StringIO()
        csv_writer = csv.writer(csv_buffer)
        csv_writer.writerow(data[0].keys())
        for record in data:
            csv_writer.writerow(record.values())
        csv_buffer.seek(0)
        csv_data = base64.b64encode(csv_buffer.read().encode())
        self.data_file = csv_data

    def write_xlsx_data(self):
        data = self.get_data()
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        base_style = workbook.add_format({'text_wrap': True})
        header_style = workbook.add_format({'bold': True})
        header_bold_style = workbook.add_format(
            {'bold': True, 'bg_color': '#e9ecef', 'font_size': 14, 'num_format': 'yyyy-mm-dd'})
        date_style = workbook.add_format(
            {'text_wrap': True, 'num_format': 'yyyy-mm-dd'})
        datetime_style = workbook.add_format(
            {'text_wrap': True, 'num_format': 'yyyy-mm-dd hh:mm:ss'})
        float_format = '#,##0.00'
        sheet = workbook.add_worksheet()

        sheet.merge_range('A1:E1', "Receivable Detail", header_bold_style)
        sheet.merge_range('F1:H1', self.end_date, header_bold_style)
        sheet.write_row(1, 0, data[0].keys(), header_style)
        row = 2
        for record in data:
            for i, value in enumerate(record.values()):
                cell_style = base_style
                if isinstance(value, str):
                    value = value.replace("\r", " ")
                elif isinstance(value, datetime):
                    cell_style = datetime_style
                elif isinstance(value, date):
                    cell_style = date_style
                elif isinstance(value, float):
                    cell_style.set_num_format(float_format)
                sheet.write(row, i, value, cell_style)
            row += 1
        workbook.close()
        xlsx_data = base64.b64encode(output.getvalue())
        self.data_file = xlsx_data

    def export_csv_report(self):
        self.write_csv_data()
        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{self._name}/{self.id}/data_file/Receivable_Detail_{self.end_date.strftime("%m_%d_%Y")}.csv?download=true',
            'target': 'self',
        }

    def export_xlsx_report(self):
        self.write_xlsx_data()
        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{self._name}/{self.id}/data_file/Receivable_Detail_{self.end_date.strftime("%m_%d_%Y")}.xlsx?download=true',
            'target': 'self',
        }
