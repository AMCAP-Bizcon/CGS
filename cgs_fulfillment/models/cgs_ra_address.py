from odoo import api, models, fields, exceptions


class CgsRaAddress(models.Model):
    _name = 'cgs.ra.address'
    _inherit = ["format.address.mixin", "mail.thread", "mail.activity.mixin"]
    _inherits = {"res.partner": "partner_id"}

    partner_id = fields.Many2one(
        "res.partner",
        string="RA Address",
        help="Contact for the RA Address.",
        required=True,
        ondelete="restrict",
        auto_join=True,
        index=True,
    )
    jurisdiction_id = fields.Many2one(
        'product.attribute.value',
        domain="[('attribute_id.name', '=', 'Jurisdiction')]",
        required=True,
    )
    company_id = fields.Many2one(
        string="Business Unit",
        related="partner_id.company_id",
        default=lambda self: self.env.company.id,
        inherited=True,
        readonly=False,
        required=True,
        store=True,
    )
    name = fields.Char(
        "RA Name",
        related="partner_id.name",
        default=lambda self: self.env.company.name,
        inherited=True,
        readonly=False,
        required=True,
    )
    cgs_type = fields.Selection(
        related="partner_id.cgs_type",
        inherited=True,
        default="address",
    )
    type = fields.Selection(
        related="partner_id.type",
        inherited=True,
        default="contact",
    )
    is_company = fields.Boolean(
        related="partner_id.is_company",
        inherited=True,
        default=True,
    )
    _sql_constraints = [
        (
            "unique_ra_address_by_jurisdiction_and_company",
            "UNIQUE(company_id, jurisdiction_id)",
            "Only one RA address can be record for a business unit on one jurisdiction."
        ),
        (
            "unique_ra_address_by_partner",
            "UNIQUE(partner_id)",
            "This contact is already related to other RA address."
        )
    ]

    @api.model
    def _get_address_format(self):
        return self.partner_id._get_address_format()

    def _prepare_display_address(self, without_company=False):
        return self.partner_id._prepare_display_address(without_company)

    def _display_address(self, without_company=False):
        return self.partner_id._display_address(without_company)

    @api.model
    def _fields_view_get(self, *args, view_type='form', **kwargs):
        res = super()._fields_view_get(*args, view_type=view_type, **kwargs)
        if view_type == 'form':
            res['arch'] = self._fields_view_get_address(res['arch'])
        return res

    @api.model
    def get_address(self, company, jurisdiction, for_ra=True):
        """Get an inmutable snapshot from the RA Address"""
        res = self.search(
            [("company_id", "=", company.id), ("jurisdiction_id", "=", jurisdiction.id)],
            limit=1,
        )
        if res:
            return res.partner_id.copy(
                default={
                    # Specify duplication source only if the flag is set
                    "duplicated_from_id": res.partner_id.id if for_ra else None,
                    "name": res.name,
                    "email": res.email,
                })
        return res.parent_id

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("state_id") and not vals.get("jurisdiction_id"):
                jurisdiction = self._get_default_jurisdiction_id(vals["state_id"])
                if jurisdiction:
                    vals["jurisdiction_id"] = jurisdiction.id
        return super(CgsRaAddress, self).create(vals_list)

    @api.onchange("state_id")
    def get_jurisdiction_from_state_id(self):
        jurisdiction = self._get_default_jurisdiction_id(self.state_id)
        if jurisdiction:
            self.jurisdiction_id = jurisdiction

    def _get_default_jurisdiction_id(self, state_id):
        if not isinstance(state_id, models.Model):
            state_id = self.env["res.country.state"].browse(state_id)
        if state_id:
            return self.env["product.attribute.value"].search(
                [
                    ('attribute_id.name', '=', 'Jurisdiction'),
                    ("name", "=", state_id.name)
                ],
                limit=1,
            ) or self.env["product.attribute.value"].search(
                [
                    ('attribute_id.name', '=', 'Jurisdiction'),
                    ("name", "ilike", state_id.name)
                ],
                limit=1,
            )


class ResPartner(models.Model):
    _inherit = 'res.partner'

    duplicated_from_id = fields.Many2one("res.partner")

    def write(self, vals):
        # Make address, name, phone, company_id inmutables for contacts
        # duplicated from RA address.
        inmutable_record_fields = self._address_fields() + ["name", "phone", "company_id", "email", "county", "agent_number"]
        if any(f in vals for f in inmutable_record_fields) and any(record.duplicated_from_id for record in self):
            raise exceptions.ValidationError("An RA Address Instance cannot be modified.")
        return super(ResPartner, self).write(vals)

    def _where_calc(self, domain, active_test=True):
        # Hide duplicated from search, these are used only for historical tracking.
        if active_test and self._context.get("active_test", True):
            if not any(item[0] == "duplicated_from_id" for item in domain):
                domain = [("duplicated_from_id", '=', False)] + domain
        return super()._where_calc(domain, active_test)
