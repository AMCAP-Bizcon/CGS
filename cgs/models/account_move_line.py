import csv
import io

from odoo import api, models, fields


class AccountMoveLine(models.Model):
    _name = "account.move.line"
    _inherit = ['account.move.line', 'sorted.lines.mixin']
    sale_line_id = fields.Many2one("sale.order.line", compute="compute_sale_line_id", store=True)
    product_template_id = fields.Many2one(related='product_id.product_tmpl_id', string='Service')
    subscription_start_date = fields.Date(related='sale_line_id.subscription_start_date')
    subscription_end_date = fields.Date(related='sale_line_id.subscription_end_date')
    expedite_cost = fields.Float(compute='_compute_costs', default='', store=True)
    service_fee = fields.Float(compute='_compute_costs', default='', store=True)
    base_cost = fields.Float(compute='_compute_costs', default='', store=True)
    jurisdiction_id = fields.Many2one(related='sale_line_id.jurisdiction_id')
    jurisdiction = fields.Char(related='jurisdiction_id.name', string='Jurisdiction', default='')
    filing_speed = fields.Char(related='sale_line_id.filing_speed_id.name', string='Filing Speed', default='')
    payment_method_line_id = fields.Many2one(related='payment_id.payment_method_line_id')
    jurisdiction_type_id = fields.Many2one(related='sale_line_id.jurisdiction_type_id', string='Jurisdiction Type')
    sub_jurisdiction_id = fields.Many2one(related='sale_line_id.sub_jurisdiction_id', string='Sub Jurisdiction')
    search_term_id = fields.Many2one(related='sale_line_id.search_term_id')
    matter_number = fields.Char(related='sale_line_id.order_id.matter_number')

    service_period = fields.Char(compute='_compute_service_period', store=True)

    @api.depends('sale_line_ids')
    def compute_sale_line_id(self):
        for record in self:
            if len(record.sale_line_ids) > 1:
                #There should only be one journal line item per order line item. Can't think of a scenario where this occurs.
                raise Exception("account move line to sale line is not 1 to 1")
            record.sale_line_id = record.sale_line_ids

    @api.depends("sale_line_ids.expedite_cost", "sale_line_ids.base_cost", "sale_line_ids.service_fee")
    def _compute_costs(self):
        for record in self:
            """Compute expedite_cost, service_fee, and base_cost for account move lines.
    
            Only computes values for move lines that have an associated sale order line.
            This prevents overwriting manually set values on move lines
            that doesnt have a associated sale order line
            """
            if record.sale_line_id:
                record.expedite_cost = sum(record.sale_line_ids.mapped("expedite_cost"))
                record.service_fee = sum(record.sale_line_ids.mapped("service_fee"))
                record.base_cost = sum(record.sale_line_ids.mapped("base_cost"))

    @api.depends("subscription_start_date", "subscription_end_date")
    def _compute_service_period(self):
        for record in self:
            record.service_period = ''
            if record.subscription_start_date:
                start = fields.Date.from_string(record.subscription_start_date).strftime('%m/%y')
                end = fields.Date.from_string(record.subscription_end_date).strftime('%m/%y') if record.subscription_end_date else ""
                record.service_period = f'{start} - {end}'

    def _get_invoice_csv_report_content(self):
        """
        Generates the CSV content for an invoice report.

        This method creates a CSV file content in memory using StringIO and the `csv`
        module. It writes the column headers defined by `_get_invoice_csv_report_headers`
        and the report lines defined by `_get_invoice_csv_report_lines`. The generated
        CSV string is returned as the content for the report.

        Returns:
            str: The resultant CSV content as a string.
        """
        with io.StringIO() as output:
            writer = csv.writer(output)
            writer.writerow(self._get_invoice_csv_report_headers())
            writer.writerows(self._get_invoice_csv_report_lines())
            csv_content = output.getvalue()
            return csv_content

    def _get_invoice_csv_report_lines(self):
        """
        Returns lines of a CSV report for invoices.

        This method generates the lines for a CSV report by utilizing the
        data obtained from the invoice fields. It prepares the lines for
        successfully exporting the report through the `export_data` method.
        
        Properly sorted CSV lines: Entity → Jurisdiction → Service

        Returns:
            list: A list of strings representing the lines of the CSV report.
        """
        lines = self
        # Step 1 — Sort recordset
        sorted_lines = lines.sorted(
            key=lambda l: (
                (l.sale_line_id.entity_id.name or "").lower(),
                (l.sale_line_id.jurisdiction_name or "").lower(),
                (l.product_id.name or "").lower(),
            )
        )
        # Step 2 — Export using sorted IDs
        exported = sorted_lines.export_data(
            self._get_invoice_csv_report_fields()
        )["datas"]
        return exported

    def _get_invoice_csv_report_fields(self):
        """
        _get_invoice_csv_report_fields(self)

        Generates a list of field names to include in an invoice CSV report.

        Returns:
            list[str]: A list of string field names for the invoice CSV report.
        """
        return [
            "order_id",
            "product_template_id",
            "jurisdiction_id",
            "matter_number",
            "service_period",
            "service_fee",
            "base_cost",
            "expedite_cost",
            "quantity",
            "price_total",
        ]

    def _get_invoice_csv_report_headers(self):
        """
        Returns the headers for the invoice CSV report.

        This method retrieves the string values of the fields that are included
        in the invoice CSV report. The fields are obtained from the helper method
        `_get_invoice_csv_report_fields`.

        Return:
            list[str]: A list of header strings corresponding to the invoice CSV
            report fields.
        """
        return [self._fields[f].string for f in self._get_invoice_csv_report_fields()]
