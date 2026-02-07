from odoo import models, fields, api, tools


class SaleOrderMatterNumberMatch(models.Model):
    _name = "cgs.sale.order.matter.number.match"
    _auto = False
    _rec_name = "name"

    id = fields.Integer(string="Order Id")
    name = fields.Char(string="Matter Number")
    ordered_for_id = fields.Integer(string="Order for")

    def init(self):
        self.env.cr.execute(f"""
            CREATE OR REPLACE VIEW {self._table} AS (
                SELECT so.id, so.matter_number AS name, p.parent_id as ordered_for_id
                FROM sale_order so
                INNER JOIN res_partner p ON so.partner_invoice_id = p.id
                WHERE so.matter_number IS NOT NULL AND so.matter_number <> ''
            )
        """)

