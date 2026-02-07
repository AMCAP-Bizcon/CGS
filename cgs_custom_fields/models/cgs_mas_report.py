import base64
import io
import logging
from datetime import date, datetime, time

import pytz
import xlsxwriter
from odoo.addons.cgs.const import PRODUCT_ID_FORMATION, PRODUCT_ID_QUALIFICATION, PRODUCT_NAME_CHANGE_OF_AGENT, \
    PRODUCT_ID_MERGER, PRODUCT_NAME_RA, PRODUCT_NAME_AR
from odoo.addons.cgs_custom_fields.const import MAS_REPORT_HEADER, MONTHLY_TRANSACTIONAL_REPORT_HEADER
from pytz import timezone

from odoo import models, fields, _
from odoo.tools.date_utils import subtract, get_month

_logger = logging.getLogger(__name__)


class CgsMasReport(models.TransientModel):
    _name = "cgs.mas.report"
    _description = "CGS MAS Report"

    partner_id = fields.Many2one('res.partner', string='Account', domain=lambda self: self._get_account_domain())
    date_from = fields.Date(string='Start Date', required=True, default=lambda self: fields.Date.subtract(fields.Date.start_of(fields.Date.today(), 'month'), months=1))
    date_to = fields.Date(string='End Date', required=True, default=lambda self: fields.Date.end_of(fields.Date.subtract(fields.Date.today(), months=1), 'month'))
    report_type = fields.Selection(
        selection=[('mas', 'MAS Report'), ('monthly', 'Monthly Transactional Report')],
        default='mas', required=True
    )

    # The requirement for these reports is to always use eastern time for report context
    # If this needs to be extended in the future the timezone could be set by the scheduled process running it
    # as a parameter
    report_timezone = timezone('America/New_York')

    group_by_account = fields.Boolean(string='Account')
    group_by_service = fields.Boolean(string='Service')

    def _get_account_domain(self):
        return [
            ('cgs_type', '=', 'account'),
            ('enrollment_services', 'in', [
                self.env.ref('cgs.cgs_enrollment_service_gems').id,
                self.env.ref('cgs.cgs_enrollment_gems_lite').id
            ])
        ]

    def generate_report(self):
        if self.report_type == 'mas':
            output, sale_order_lines, failed_ids = self.mas_report_export()
            filename = 'Mas_Report.xlsx'
        else:
            output, sale_order_lines, failed_ids = self.monthly_transactional_report_export()
            filename = 'Monthly_transactional_report.xlsx'
        return self.get_export_file(output, filename)

    def get_export_file(self, output, file_name):
        export = base64.b64encode(output.getvalue())
        mas_report_export = self.env['cgs.mas.report.export'].create(
            {'excel_download': export, 'name': file_name})

        return {
            'name': _('Download'),
            'view_type': 'form',
            'view_mode': 'form',
            'res_model': 'cgs.mas.report.export',
            'res_id': mas_report_export.id,
            'view_id': self.env.ref('cgs_custom_fields.mas_report_export_form_view').id,
            'type': 'ir.actions.act_window',
            'target': 'new',
        }
    
    def _get_line_items(self, product_tmpl_ids=None):
        line_ids = self._context.get('line_ids', False)
        if line_ids:
            domain = [('id', 'in', line_ids)]
        else:
            # Localize start/end to report's timezone
            start_dt_local = self.report_timezone.localize(datetime.combine(self.date_from, time.min))
            end_dt_local = self.report_timezone.localize(datetime.combine(self.date_to, time.max))

            domain = [
                ('fulfillment_workflow_id.status_updated_timestamp', '>=', start_dt_local),
                ('fulfillment_workflow_id.status_updated_timestamp', '<=', end_dt_local),
            ]
        domain += [
            ('order_id.state', '=', 'sale'),
            ('fulfillment_status', '=', 'complete')
        ]
        if product_tmpl_ids:
            domain.append(('product_id.product_tmpl_id', 'in', product_tmpl_ids))
        if self.partner_id:
            domain.append(('order_id.ordered_for_id', '=', self.partner_id.id))
        else:
            domain.append(('order_id.ordered_for_id.enrollment_services', 'in', [
                self.env.ref('cgs.cgs_enrollment_service_gems').id,
                self.env.ref('cgs.cgs_enrollment_gems_lite').id
            ]))

        sale_order_lines = self.env['sale.order.line'].search(domain, order='order_id desc')
        if self.group_by_account:
            sale_order_lines = sale_order_lines.sorted(key=lambda r: (r.order_id.ordered_for_id.name or "").lower())
        elif self.group_by_service:
            sale_order_lines = sale_order_lines.sorted(key=lambda r: (r.product_id.product_tmpl_id.name or "").lower())
        return sale_order_lines



    def _get_mas_lines_via_sql(self):
        """
        Returns sale.order.line records that qualify for MAS report
        using SQL-derived completion_date logic.
        """

        parent_service_tmpl_ids = [
            self.env.ref(PRODUCT_ID_FORMATION).id,
            self.env.ref(PRODUCT_ID_QUALIFICATION).id,
            self.env.ref(PRODUCT_NAME_CHANGE_OF_AGENT).id,
            self.env.ref(PRODUCT_ID_MERGER).id,
        ]

        start_dt = self.report_timezone.localize(
            datetime.combine(self.date_from, time.min)
        )
        end_dt = self.report_timezone.localize(
            datetime.combine(self.date_to, time.max)
        )
        if self.partner_id:
            partner_ids = self.partner_id.ids
        else:
            partner_ids = self.env["res.partner"].search([
                (
                    'enrollment_services',
                    'in',
                    [
                        self.env.ref('cgs.cgs_enrollment_service_gems').id,
                        self.env.ref('cgs.cgs_enrollment_gems_lite').id
                    ]
                )
            ]).ids

        params = {
            'parent_ids': list(parent_service_tmpl_ids),
            'partner_ids': partner_ids,
            'start_dt': start_dt,
            'end_dt': end_dt,
        }

    

        query = f"""
            SELECT calculated.id
            FROM (
                SELECT
                    sol.id,
                    COALESCE(
                        CASE
                            -- Parent product lines
                            WHEN sol.product_template_id = ANY(%(parent_ids)s)
                            THEN sol.fulfillment_status_updated_timestamp

                            -- Child product lines: inherit parent completion date
                            ELSE (
                                SELECT MAX(sol2.fulfillment_status_updated_timestamp)
                                FROM sale_order_line sol2
                                WHERE sol2.order_id = sol.order_id
                                AND sol2.actual_jurisdiction_id = sol.actual_jurisdiction_id
                                AND sol2.product_template_id = ANY(%(parent_ids)s)
                            )
                        END,
                        -- Orphan fallback
                        sol.fulfillment_status_updated_timestamp
                    ) AS completion_date,
                    COALESCE(
                        CASE
                            -- Parent product lines
                            WHEN sol.product_template_id = ANY(%(parent_ids)s)
                            THEN sol.fulfillment_status

                            -- Child product lines: inherit parent completion date
                            ELSE (
                                SELECT MAX(sol2.fulfillment_status)
                                FROM sale_order_line sol2
                                WHERE sol2.order_id = sol.order_id
                                AND sol2.actual_jurisdiction_id = sol.actual_jurisdiction_id
                                AND sol2.product_template_id = ANY(%(parent_ids)s)
                            )
                        END,
                        -- Orphan fallback
                        sol.fulfillment_status
                    ) AS fulfillment_status
                FROM sale_order_line sol
                JOIN sale_order so ON so.id = sol.order_id
                WHERE
                    so.state = 'sale'
                    AND sol.fulfillment_status = 'complete'
                    AND so.ordered_for_id = ANY(%(partner_ids)s)
            ) calculated
            WHERE calculated.completion_date
                BETWEEN %(start_dt)s AND %(end_dt)s
                AND calculated.fulfillment_status = 'complete'
            ORDER BY calculated.completion_date
        """

        self.env.cr.execute(query, params)
        line_ids = [row[0] for row in self.env.cr.fetchall()]

        return self.env['sale.order.line'].browse(line_ids)



    def monthly_transactional_report_export(self):
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {"in_memory": True})
        sheet = workbook.add_worksheet('Sales')
        sheet.write_row(0, 0, MONTHLY_TRANSACTIONAL_REPORT_HEADER)
        column = len(MONTHLY_TRANSACTIONAL_REPORT_HEADER)
        row = 1

        monthly_transaction_report_tag = self.env.ref('cgs.exclude_products', raise_if_not_found=False)
        selected_services = self.env['product.template'].search([
            ('tag_ids', 'not in', monthly_transaction_report_tag.ids if monthly_transaction_report_tag else [])
        ])
        sale_order_lines = self._get_line_items(selected_services.ids)
        custom_fields_columns = {}
        mas_export_id = self.env.ref('cgs_custom_fields.cgs_custom_field_export_mas_report')
        failed_ids = []
        for line in sale_order_lines:
            row, column, failed = line.write_report_line(sheet, row, column, custom_fields_columns, mas_export_id, self.report_type)
            if failed:
                failed_ids.append(line.id)
        workbook.close()
        return output, sale_order_lines, failed_ids

    def mas_report_export(self):
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {"in_memory": True})
        sheet = workbook.add_worksheet('Sales')

        sheet.write_row(0, 0, MAS_REPORT_HEADER)
        row = 1
        column = len(MAS_REPORT_HEADER)

        final_lines = self._get_mas_lines_via_sql()
        # Optional grouping (unchanged)
        if self.group_by_account:
            final_lines = final_lines.sorted(
                key=lambda r: (r.order_id.ordered_for_id.name or "").lower()
            )
        elif self.group_by_service:
            final_lines = final_lines.sorted(
                key=lambda r: (r.product_id.product_tmpl_id.name or "").lower()
            )
        mas_export_id = self.env.ref(
            'cgs_custom_fields.cgs_custom_field_export_mas_report'
        )

        custom_fields_columns = {}
        failed_ids = []

        for line in final_lines:
            row, column, failed = line.write_report_line(
                sheet,
                row,
                column,
                custom_fields_columns,
                mas_export_id,
                self.report_type
            )
            if failed:
                failed_ids.append(line.id)

        workbook.close()
        return output, final_lines, failed_ids


    def _generate_attachment(self):
        if self.report_type == 'mas':
            output, sale_order_lines, failed_ids = self.mas_report_export()
            filename = 'Mas_Report.xlsx'
        else:
            output, sale_order_lines, failed_ids = self.monthly_transactional_report_export()
            filename = 'Monthly_transactional_report.xlsx'
        if len(sale_order_lines) == len(failed_ids):
            # No need to send email if report is empty
            return False, sale_order_lines, failed_ids
        output.seek(0)
        xlsx_data = output.read()
        output.close()
        attachment = self.env['ir.attachment'].create({
            'name': filename,
            'type': 'binary',
            'datas': base64.b64encode(xlsx_data),
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            'res_model': self._name,
            'res_id': self.id,
        })
        return attachment, sale_order_lines, failed_ids

    def send_mas_monthly_files(self, report_type='mas', manual_options=None):
        if manual_options:
            start_date = manual_options.get('start_date')
            end_date = manual_options.get('end_date')
            line_ids = manual_options.get('line_ids')
            subject_date = ''
        else:
            if report_type == 'mas':
                # MAS defaults to daily rather than monthly
                start_date = end_date = fields.Date.subtract(fields.Date.today(), days=1)
                subject_date = fields.Date.to_string(start_date)
            else:
                start_date, end_date = get_month(subtract(date.today(), months=1))
                subject_date = start_date.strftime("%B %Y")


            line_ids = None

        config = self.env['ir.config_parameter'].sudo()
        recipients = None
        if report_type == 'mas':
            subject = f'MAS Report {subject_date}'
            report_name = 'daily MAS report'
            recipients = config.get_param('cgs.mas_report_receiver_emails')
        elif report_type == 'monthly':
            subject = f'Monthly Transactional Report {subject_date}'
            report_name = 'monthly Transactional report'
            recipients = config.get_param('cgs.monthly_transactional_report_receiver_emails')
        else:
            return
        self = self.create({'date_from': start_date, 'date_to': end_date, 'report_type': report_type})
        template = self.env.ref('cgs_custom_fields.email_template_mas_monthly_report')
        attachment, sale_order_lines, failed_ids = self.with_context(
            {'is_cron': True, 'line_ids': line_ids, 'tz': self.report_timezone.zone})._generate_attachment()

        if not attachment:
            _logger.info(f'Empty {report_name} generated. Email will not be sent.')
            return
        template.attachment_ids = attachment

        ctx = {
            "email_to": recipients,
            "notif_layout": 'mail.mail_notification_light',
            "start_date": fields.Date.to_string(start_date),
            "end_date": fields.Date.to_string(end_date),
            "subject": subject,
            "report_name": report_name,
        }
        template.with_context(ctx).send_mail(self.id, force_send=True)
        if report_type == 'monthly':
            # Mark the line items which are sent for monthly transactional report as sent
            sale_order_lines.filtered(lambda line: line.id not in failed_ids).write({'date_sent_monthly_transactional': fields.Datetime.now()})

class CgsMasReportExport(models.TransientModel):
    _name = 'cgs.mas.report.export'
    _description = 'CGS Mas Report Export'

    excel_download = fields.Binary('Download Excel', readonly=True)
    name = fields.Char('File Name', readonly=True)
