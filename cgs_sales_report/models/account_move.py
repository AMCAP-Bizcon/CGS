from odoo import models
HEADER = (
    "INVOICE_DATE|INVOICE_NUMBER|CLIENT_ID|LAW_FIRM_MATTER_ID|INVOICE_TOTAL|BILLING_START_DATE|"
    "BILLING_END_DATE|INVOICE_DESCRIPTION|LINE_ITEM_NUMBER|EXP/FEE/INV_ADJ_TYPE|"
    "LINE_ITEM_NUMBER_OF_UNITS|LINE_ITEM_ADJUSTMENT_AMOUNT|LINE_ITEM_TOTAL|LINE_ITEM_DATE|"
    "LINE_ITEM_TASK_CODE|LINE_ITEM_EXPENSE_CODE|LINE_ITEM_ACTIVITY_CODE|TIMEKEEPER_ID|"
    "LINE_ITEM_DESCRIPTION|LAW_FIRM_ID|LINE_ITEM_UNIT_COST|TIMEKEEPER_NAME|TIMEKEEPER_CLASSIFICATION|"
    "CLIENT_MATTER_ID[]"
)


class AccountMove(models.Model):
    _inherit = 'account.move'

    def generate_ledes_report_psv(self):
        output = ["LEDES1998B[]", "", HEADER, ""]
        line_counter = 1
        for move in self:
            for line in move.line_ids:
                for ledes_type in ("fee", "exp", "discount"):
                    line_text = line.generate_ledes_line(ledes_type, line_counter)
                    if line_text:
                        output.append(line_text)
                        line_counter += 1
        return "\n".join(output)
