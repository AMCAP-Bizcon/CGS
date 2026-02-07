from odoo import models, fields, api
from odoo.exceptions import ValidationError
from .cgs_routing_constants import GOV_DOCS_ROUTING_TYPE


class CgsDocumentType(models.Model):
    _name = 'cgs.document.type'
    _description = 'CGS Document Type'

    name = fields.Char(string='Name', required=True)
    description = fields.Text(string='Description')
    active = fields.Boolean(string='Active', default=True)

    routing_type = fields.Char(
        string='Routing Type',
        tracking=True,
        help="The routing type, automatically set based on the menu context."
    )

    @api.model
    def create(self, vals):
        """Automatically create a new record if it doesn't exist."""
        if 'name' in vals:
            vals['name'] = vals['name'].strip().lower()
        domain = [('name', '=', vals['name'])]
        routing_type = vals.get("routing_type") or self.env.context.get('default_routing_type')
        if routing_type:
            domain.append(('routing_type', '=', routing_type))

        existing_record = self.search(domain, limit=1)
        if existing_record:
            return existing_record
        if self.env.context.get('default_routing_type') == GOV_DOCS_ROUTING_TYPE:
            raise ValidationError("You cannot create new document types in GOV context.")
        return super(CgsDocumentType, self).create(vals)

    @api.model
    def name_search(self, name='', args=None, operator='ilike', limit=100):
        """Enable name-based matching and dynamic record creation."""
        args = args or []
        if name:
            args += [('name', operator, name)]
        if self.env.context.get('import_file', False):
            results = super(CgsDocumentType, self).name_search(name, args, operator, limit)
            if not results and name:
                new_record = self.create({'name': name})
                return [(new_record.id, new_record.name)]
            return results
        return super(CgsDocumentType, self).name_search(name, args, operator, limit)