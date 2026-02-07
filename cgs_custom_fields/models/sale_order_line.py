from odoo import models, fields, api, exceptions
from odoo.addons.cgs.const import PRODUCT_ID_FORMATION, PRODUCT_ID_QUALIFICATION, PRODUCT_NAME_CHANGE_OF_AGENT, PRODUCT_NAME_RA, \
    PRODUCT_NAME_AR, PRODUCT_NAME_AR_OPT_IN, PRODUCT_NAME_AR_RENEWAL, PRODUCT_NAME_RA_RENEWAL
import logging

_logger = logging.getLogger(__name__)


class SaleOrderLine(models.Model):
    _name = 'sale.order.line'
    _inherit = ['sale.order.line', 'cgs.custom.field.mixin']

    date_sent_monthly_transactional = fields.Date(string='Sent to COSMOS', readonly=True)
    is_mas_failed = fields.Boolean(default=False, string="MAS - failed lines", readonly=True)
    is_monthly_transactional_failed = fields.Boolean(default=False, string="Monthly Transactional Report - failed lines", readonly=True)
    is_order_line_custom_field_available = fields.Boolean(compute='_compute_is_order_line_custom_field_available')

    def _get_report_data(self, report_type):
        fulfillment_workflow = self.fulfillment_workflow_id
        fulfillment = fulfillment_workflow._get_subtask()

        if report_type == "monthly":
            row_values = [
                self.order_id.user_id.name if self.order_id.user_id else '',  # 0 Account Manager
                self.order_id.ordered_for_id.name,  # 1 Account Name
                '',  # 2 Invoicing Notes
                self.order_id.name,  # 3 Order Number
                fulfillment.entity_id.name if fulfillment.entity_id else '',  # 4 Entity Name
                self.jurisdiction_id.name if self.jurisdiction_id else '',  # 5 Jurisdiction
                self.product_id.product_tmpl_id.name,  # 6 Product Name
                getattr(fulfillment, 'filing_type', '') or '',  # 7 Filing Type
                fields.Date.to_string(self.order_id.date_order),  # 8 Order Start Date
                fulfillment_workflow.status_updated_timestamp and fields.Date.to_string(
                    fulfillment_workflow.status_updated_timestamp) or "",  # 9 Date Closed/Completed
                self.order_id.ro_ordered_by_id.name,  # 10 Customer Authorized By
                self.product_uom_qty,  # 11 Quantity
                self.service_fee,  # 12 Unit Price
                self.base_cost + self.expedite_cost,  # 13 State Fee
                "", "", "", "",  # 14-17
                "",  # 18 TODO: Shipping Cost
                self.price_total,  # 19 Total Order Amount
                "", "",  # 20-21
            ]

        elif report_type == "mas":
            effective_date = self.get_gems_effective_date(fulfillment, fulfillment_workflow)
            row_values = [
                self.order_id.user_id.name if self.order_id.user_id else '',
                self.order_id.ordered_for_id.name,  # 0 Account Name
                fulfillment.entity_id.name if fulfillment.entity_id else '',  # 1 Entity Name
                self.order_id.name,  # 2 Order Number
                self.jurisdiction_id.name if self.jurisdiction_id else '',  # 3 Jurisdiction
                fulfillment.entity_id.domestic_jurisdiction_id.name if (
                        fulfillment.entity_id and fulfillment.entity_id.domestic_jurisdiction_id) else '',
                # 4 Formation Jurisdiction
                getattr(fulfillment, 'filing_type', '') or '',  # 5 Filing Type
                self.product_id.product_tmpl_id.name,  # 6 Product Name
                fulfillment.entity_unit_id.state_file_number if (
                        fulfillment.entity_unit_id and fulfillment.entity_unit_id.state_file_number) else '',
                # 7 State Identification #
                fulfillment.filing_date and fields.Date.to_string(fulfillment.filing_date) or "",
                # 8 Date Domestically Formed
                fulfillment.qualification_date and fields.Date.to_string(fulfillment.qualification_date) or "",
                # 9 Date of Foreign Qualification
                effective_date if effective_date else "",  # 10 GEMS Effective Date
                fulfillment.entity_unit_id.notes if (
                        fulfillment.entity_unit_id and fulfillment.entity_unit_id.notes) else '',  # 11 Unit Notes
                fulfillment.date_filed and fields.Date.to_string(fulfillment.date_filed) or "",  # 12 Date Filed
                fulfillment_workflow.status_updated_timestamp and fields.Date.to_string(
                    fields.Datetime.context_timestamp(self, fulfillment_workflow.status_updated_timestamp)) or "" # 13 Completed Date
            ]

        else:
            raise ValueError(f"Unknown report_type: {report_type}")

        return row_values

    def write_report_line(self, sheet, row, column, custom_fields_columns, mas_export_id, report_type):
        is_cron = self._context.get('is_cron', False)
        failed = False
        try:
            # Fixed columns
            row_values = self._get_report_data(report_type)
            sheet.write_row(row, 0, row_values)

            # Custom field values
            custom_fields = (
                    self.order_id.custom_field_value_ids.filtered(
                        lambda cf: mas_export_id in cf.field_id.export_ids
                    )
                    | self.entity_id.custom_field_value_ids.filtered(
                        lambda cf: mas_export_id in cf.field_id.export_ids
                    )
                    | self.custom_field_value_ids.filtered(
                        lambda cf: mas_export_id in cf.field_id.export_ids
                    )
            )
            for custom_field in custom_fields:
                if custom_field.field_id.field_type == 'text':
                    value = custom_field.value_text
                elif custom_field.field_id.field_type == 'dropdown':
                    value = custom_field.value_selection if custom_field.value_selection else ''
                else:
                    value = 'Yes' if custom_field.value_boolean else ''

                if custom_field.field_id.name in custom_fields_columns:
                    sheet.write(row, custom_fields_columns[custom_field.field_id.name], value)
                else:
                    custom_fields_columns[custom_field.field_id.name] = column
                    sheet.write(0, column, custom_field.field_id.name)
                    sheet.write(row, column, value)
                    column += 1
            row += 1
            # On resend if it succeeded, remove failed flag
            if report_type == 'mas' and self.is_mas_failed:
                self.is_mas_failed = False
            elif report_type == 'monthly' and self.is_monthly_transactional_failed :
                self.is_monthly_transactional_failed = False
        except Exception as e:
            _logger.exception(f'MAS report line error: {self.item_number} {report_type} {e}')
            failed = True
            if is_cron:
                if report_type == 'mas':
                    self.is_mas_failed = True
                elif report_type == 'monthly':
                    self.is_monthly_transactional_failed = True
        return row, column, failed

    def get_gems_effective_date(self, fulfillment, fulfillment_workflow):
        effective_date = fulfillment.date_filed
        if self.product_id.product_tmpl_id == self.env.ref(PRODUCT_ID_FORMATION):
            effective_date = fulfillment.filing_date
        elif self.product_id.product_tmpl_id == self.env.ref(PRODUCT_ID_QUALIFICATION):
            effective_date = fulfillment.qualification_date
        elif self.product_id.product_tmpl_id == self.env.ref(PRODUCT_NAME_CHANGE_OF_AGENT):
            effective_date = fulfillment_workflow.coa_filing_date
        elif self.product_id.product_tmpl_id in [
            self.env.ref(PRODUCT_NAME_RA),
            self.env.ref(PRODUCT_NAME_AR),
            self.env.ref(PRODUCT_NAME_AR_OPT_IN),
            self.env.ref(PRODUCT_NAME_AR_RENEWAL),
            self.env.ref(PRODUCT_NAME_RA_RENEWAL)
        ]:
            if fulfillment.filing_type == 'foreign':
                effective_date = fulfillment.qualification_date
            elif fulfillment.filing_type == 'domestic':
                effective_date = fulfillment.filing_date
        return fields.Date.to_string(effective_date) if effective_date else ""

    def get_transactional_report_order_lines_action(self):
        monthly_transaction_report_tag = self.env.ref(
            'cgs.exclude_products',
            raise_if_not_found=False
        )

        domain = [
            ('display_type', '=', False),
            ('fulfillment_status', '=', 'complete'),
            ('order_id.ordered_for_id.enrollment_services', 'in', [
                self.env.ref('cgs.cgs_enrollment_service_gems').id,
                self.env.ref('cgs.cgs_enrollment_gems_lite').id
            ]),
        ]

        if monthly_transaction_report_tag:
            domain.append(
                (
                    'product_id.product_tmpl_id.tag_ids',
                    'not in',
                    monthly_transaction_report_tag.ids
                )
            )

        return {
            'name': 'GEMS: line item view',
            'type': 'ir.actions.act_window',
            'view_mode': 'tree',
            'res_model': 'sale.order.line',
            'domain': domain,
            'context': {
                'show_mas_fields': True
            },
            'view_id': self.env.ref('cgs_custom_fields.cgs_fulfillment_mas_order_line_view_tree').id,
            'search_view_id': [self.env.ref('cgs_custom_fields.cgs_fulfillment_order_line_view_search_mas').id, 'search']
        }

    def send_file_for_failed_monthly_transactional_lines(self):
        # Send the Report for the failed lines only.
        order_lines = self.filtered(lambda line: line.is_monthly_transactional_failed)
        if not order_lines:
            _logger.error(
                "No matching sale.order.line records found for Monthly Transactional (MAS) export. "
                "selected lines: %s", self.ids
            )
            raise exceptions.UserError("No matching line item records found for Monthly Transactional export.")
        manual_options = {
            'start_date': order_lines[0].fulfillment_status_updated_timestamp,
            'end_date': order_lines[-1].fulfillment_status_updated_timestamp,
            'line_ids': order_lines.ids
        }
        self.env['cgs.mas.report'].send_mas_monthly_files(report_type='monthly', manual_options=manual_options)


    def _get_custom_field_context(self):
        context = super()._get_custom_field_context()
        context['ordered_for_id'] = self.order_id.ordered_for_id.id
        return context

    def _compute_is_order_line_custom_field_available(self):
        for record in self:
            record.is_order_line_custom_field_available = False
            res_partner = record.order_id.ordered_for_id
            custom_fields = (res_partner.custom_field_ids | res_partner.parent_id.custom_field_ids).filtered(
                lambda f: f.target_model == 'sale.order.line' and f.is_active
            ).sorted(key=lambda f: f.id)
            if len(custom_fields):
                record.is_order_line_custom_field_available = True
