from odoo import api, models, fields
from odoo.exceptions import UserError


class BillGroup(models.Model):
    _name = "cgs.bill.group"
    _description = "Bill Group"

    name = fields.Char(string="Name", required=True)
    active = fields.Boolean(default=True)
    account_id = fields.Many2one(
        "res.partner",
        store=True,
        compute="_compute_account_id",
    )
    entity_ids = fields.One2many(
        "cgs.entity",
        "bill_group_id",
        string="Entities",
    )

    @api.constrains("account_id", "name")
    def _check_unique_name(self):
        for record in self:
            domain = [
                ("name", "=", record.name),
                ("id", "!=", record.id),
                ("account_id", "in", [False, record.account_id.id]),
            ]
            if self.search(domain, limit=1):
                raise UserError(f"Bill Group name '{record.name}' already exists")

    @api.depends("entity_ids")
    def _compute_account_id(self):
        for record in self.filtered(lambda x: not x.account_id and x.entity_ids):
            record.account_id = record.entity_ids.account_id[:1]

    @api.model
    def name_search(self, name='', args=None, operator='ilike', limit=100):
        """Bypassing import of to_recepients and cc_recepients using name_search"""
        if self.env.context.get('import_file', False) and "|" in name:
            xmlid, name = name.split("|", 1)
            if '.' not in xmlid:
                xmlid = "%s.%s" % (self._context.get('_import_current_module', ''), xmlid)
            account_id = self.env["ir.fields.converter"]._xmlid_to_record_id(xmlid, self.env["res.partner"])
        else:
            account_id = self.env.context.get('default_account_id')  # Get account from context
        args = args or []
        if account_id:
            args.append(('account_id', '=', account_id))
        return super().name_search(name, args, operator, limit)