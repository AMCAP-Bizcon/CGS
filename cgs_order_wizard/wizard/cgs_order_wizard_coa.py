import traceback
from statistics import variance

from odoo import fields, models, api, Command
from odoo.exceptions import ValidationError
import logging

_logger = logging.getLogger(__name__)

class CgsOrderWizardCoa(models.TransientModel):
    _name = 'cgs.order.wizard.coa'
    _inherit = 'cgs.order.wizard.base'
    _description = 'Change of agent order wizard'

    state = fields.Selection(default='services')
    matter_number = fields.Char()
    entity_id = fields.Many2one(
        'cgs.entity',
        required=True,
    )
    entity_type = fields.Selection(
        related='entity_id.entity_type',
        readonly=True,
        required=True
    )
    domestic_jurisdiction_id = fields.Many2one(
        comodel_name='res.country.state',
        required=True,
        string='Domestic',
        domain=lambda self: self._us_jurisdiction_domain()
    )
    foreign_jurisdiction_ids = fields.Many2many(
        comodel_name='res.country.state',
        required=True,
        string='Foreign',
        domain=lambda self: self._us_jurisdiction_domain()
    )

    filing_speed_id = fields.Many2one(
        comodel_name='product.attribute.value',
        required=True,
        string='Filing Speed',
        domain=lambda self: self._filing_speed_domain()
    )

    coa_wizard_line_ids = fields.One2many(
        'cgs.order.wizard.coa.line',
        'coa_wizard_id',
        string="Generated Lines"
    )

    @api.onchange('entity_id')
    def _set_domestic_jurisdiction(self):
        if self.entity_id.domestic_jurisdiction_id:
            self.domestic_jurisdiction_id = self.entity_id.domestic_jurisdiction_id
        else:
            self.domestic_jurisdiction_id = False
        # Reset foreign jurisdictions and filing speed when entity changes
        self.foreign_jurisdiction_ids = self.filing_speed_id = False

    @api.onchange('domestic_jurisdiction_id')
    def _set_foreign_jurisdictions(self):
        domain = self._us_jurisdiction_domain()
        return {
            'domain': {
                'foreign_jurisdiction_ids': domain
            }
        }

    def action_previous(self):
        return self.wizard_id._navigate_entity()

    def _create_order_lines(self, order, entity, entity_selection):
        filing_speed = entity_selection.filing_speed_id
        needed_services = (self.wizard_id.configuration_wizard_id.agent_services |
                           self.wizard_id.configuration_wizard_id.special_representation_services |
                           self.wizard_id.configuration_wizard_id.enrollment_services)
        jurisdictions = entity_selection.domestic_jurisdiction_id | entity_selection.foreign_jurisdiction_ids
        for jurisdiction in jurisdictions:
            for service in needed_services:
                kwargs = self._set_argument_list_for_product_variant(service, entity, jurisdiction, filing_speed, 'Agency')
                product = order._get_product(**kwargs)
                #If current jurisdiction is domestic and the entity already has an active sub/order line for a service, skip order line creation
                if  jurisdiction == entity.domestic_jurisdiction_id and self._entity_has_order_line_for_domestic(entity, product.product_tmpl_id):
                    _logger.info(
                        f"For entity {entity.name} there exist an active sub/order line for service {product.product_tmpl_id.name} "
                        f"for domestic jurisdiction {entity.domestic_jurisdiction_id.name}"
                    )
                    continue
                order._create_order_line(service.name, product=product)

    # Check if the entity already has an active sub/order line for a service in the domestic jurisdiction
    def _entity_has_order_line_for_domestic(self, entity, product_template):
        return any(
            l.is_active_subscription
            and l.product_template_id == product_template
            and l.jurisdiction_name == entity.domestic_jurisdiction_id.name
            for l in entity.subscription_ids
        )


    def _set_argument_list_for_product_variant(self, product_template, entity, jurisdiction, filing_speed, jurisdiction_type):
        value_map = {
            'Jurisdiction': jurisdiction.name,
            'Entity Type': entity.entity_type,
            'Filing Speed': filing_speed.name,
            'Jurisdiction Type': jurisdiction_type,  # or dynamically decide
        }
        arguments = {
            'product_name': product_template.name,
            'entity': entity
        }
        for attribute in product_template.attribute_line_ids.mapped('attribute_id.name'):
            key = attribute
            val = value_map.get(key)
            if not val:
                continue
            if key == 'Jurisdiction':
                arguments['jurisdiction_name'] = val
            elif key == 'Entity Type':
                arguments['entity_type'] = val
            elif key == 'Filing Speed':
                arguments['filing_speed_name'] = val
            elif key == 'Sub Jurisdiction':
                arguments['sub_jurisdiction_name'] = val
            elif key == 'Jurisdiction Type':
                arguments['jurisdiction_type_name'] = val
        return arguments

    def _coa_id(self):
        coa = self.env.ref('cgs.product_template_change_of_registered_agent', raise_if_not_found=False)
        return coa.id if coa else False

    def _us_jurisdiction_domain(self):
        domain = [('country_id', '=', self.env.ref('base.us').id)]
        if self.domestic_jurisdiction_id:
            domain.append(('id', '!=', self.domestic_jurisdiction_id.id))
        return domain

    def _filing_speed_domain(self):
        return [('attribute_id', '=', 3)]

    def _entities_domain(self):
        return [('account_id', '=', self.wizard_id.ordered_by_account_id)]

    def action_show_generated_lines(self):
        self.ensure_one()

        #Check for duplicate entity lines
        existing_entity_ids = self.coa_wizard_line_ids.mapped('entity_id.id')
        if self.entity_id.id not in existing_entity_ids:
            self.write({
                'coa_wizard_line_ids': [
                    Command.create({
                        'entity_id': self.entity_id.id,
                        'matter_number': self.matter_number,
                        'domestic_jurisdiction_id': self.domestic_jurisdiction_id.id,
                        'foreign_jurisdiction_ids': [Command.set(self.foreign_jurisdiction_ids.ids)],
                        'filing_speed_id': self.filing_speed_id.id,
                    })
                ]
            })
        else:
            #Update wizard line for existing entity
            existing_line = self.coa_wizard_line_ids.filtered(lambda line: line.entity_id.id == self.entity_id.id)
            if existing_line:
                existing_line.write({
                    'matter_number': self.matter_number,
                    'domestic_jurisdiction_id': self.domestic_jurisdiction_id.id,
                    'foreign_jurisdiction_ids': [Command.set(self.foreign_jurisdiction_ids.ids)],
                    'filing_speed_id': self.filing_speed_id.id,
                })
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'view_mode': 'form',
            'res_id': self.id,
            'target': 'new',
            'context': self._context.copy()
        }

    def action_next(self):
        if len(self.foreign_jurisdiction_ids) < 1:
            raise ValidationError('Please select at least one foreign jurisdiction.')
        # Raise error if no lines generated via `Generate Lines` button
        if len(self.coa_wizard_line_ids) < 1:
            raise ValidationError('Please generate lines')
        context = self._context.copy()
        context['wizard_id'] = self.wizard_id.id
        return self.wizard_id._navigate_configuration(context)

