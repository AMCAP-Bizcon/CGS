from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    self = api.Environment(cr, SUPERUSER_ID, {})["cgs.entity.unit"]
    domain = [("ra_id", "!=", False), ("ra_id.cgs_type", "!=", "address")]
    self.search(domain).ra_id.write({"cgs_type": "address"})
