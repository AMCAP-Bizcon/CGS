from odoo import models, fields
from odoo.tools.misc import format_date


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    def generate_ledes_line(self, ledes_type, line_counter) -> str:
        self.ensure_one()
        move_id = self.move_id
        charge_type = "IF"
        if ledes_type == "fee":
            line_cost = self.service_fee * self.quantity
        elif ledes_type == "exp":
            line_cost = (self.base_cost + self.expedite_cost) * self.quantity
            charge_type = "IE"
        else:
            line_cost = -1 * self.discount
        if line_cost == 0:
            return ""

        description = ' '.join(comp for comp in [
            self.line_entity_id.name,
            self.sale_line_id.jurisdiction_id.name,
            self.line_entity_id.entity_type,
            self.product_template_id.name,
            ledes_type
        ] if comp)
        invoice_date = format_date(move_id.env, move_id.invoice_date, date_format="yyyyMMdd")
        invoice_date_due = format_date(move_id.env, move_id.invoice_date_due, date_format="yyyyMMdd")
        client_partner_id = move_id.partner_id.parent_id or move_id.partner_id
        values = [
            invoice_date,                           # INVOICE_DATE
            move_id.name,                           # INVOICE_NUMBER
            client_partner_id.number,               # CLIENT_ID
            "Corporate Creations",                  # LAW_FIRM_MATTER_ID
            f"{move_id.amount_untaxed:.2f}",        # INVOICE_TOTAL
            invoice_date,                           # BILLING_START_DATE
            invoice_date_due,                       # BILLING_END_DATE
            "",                                     # INVOICE_DESCRIPTION
            str(line_counter),                      # LINE_ITEM_NUMBER
            charge_type,                            # EXP/FEE/INV_ADJ_TYPE
            str(self.quantity),                     # LINE_ITEM_NUMBER_OF_UNITS
            f"{line_cost:.2f}",                     # LINE_ITEM_ADJUSTMENT_AMOUNT
            f"{line_cost:.2f}",                     # LINE_ITEM_TOTAL
            invoice_date,                           # LINE_ITEM_DATE
            "", "", "", "",                         # TASK, EXPENSE, ACTIVITY, TIMEKEEPER_ID
            description,                            # LINE_ITEM_DESCRIPTION
            "LAW_FIRM_ID",                          # LAW_FIRM_ID
            f"{line_cost:.2f}",                     # LINE_ITEM_UNIT_COST
            "", "", "[]"                            # TIMEKEEPER_NAME, TIMEKEEPER_CLASSIFICATION, CLIENT_MATTER_ID
        ]
        return "|".join(values)
