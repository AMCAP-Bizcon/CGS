from odoo import fields, models, api
from odoo.addons.cgs_order_wizard.const import UCC_ADD_ONS_SELECTION
from odoo.exceptions import ValidationError
import traceback
from odoo.addons.cgs_order_wizard.const import FILE_UCC_1, FILE_UCC_3, FBN_SEARCH, FBN_FILING, UCC_COPY



class CgsOrderWizardUccAddon(models.TransientModel):
    _name = 'cgs.order.wizard.ucc.addon'
    _inherit = 'cgs.order.wizard.base'
    _description = 'UCC Filing Addons'

    addon_selection_ids = fields.One2many('cgs.order.wizard.ucc.addon.selection', 'addon_wizard_id')

    def _create_order_lines(self, order_id, entity_id, search_term_ids=None):
        ucc_service_wizard_id = self.wizard_id.service_wizard_id
        copies = ucc_service_wizard_id.wizard_id.service_wizard_id.copies

        # Arbitrary value just need to be at least 1 to make sequence increment.
        sequence_increment = 5

        # Get the last sequence from order lines or default sequence value 10.
        sequence = max(order_id.order_line.mapped("sequence") or [10]) + sequence_increment
        # Loop via each chosen jurisdiction
        for attribute_combination in ucc_service_wizard_id.attribute_combination_ids:
            sub_jurisdiction, jurisdiction, jurisdiction_type = attribute_combination.sub_jurisdiction_id, attribute_combination.jurisdiction_id, attribute_combination.jurisdiction_type_id
            # Loop via each search line added on the 'Add UCC Service' wizard
            if search_term_ids:
                for search_term_id in search_term_ids:
                    # Create search term, it's corresponding regarding info and link it to order line
                    search_term = self.create_search_term_and_regarding(search_term_id)
                    line = order_id._create_order_line(ucc_service_wizard_id.service.name, jurisdiction=jurisdiction, search_term_id=search_term.id,
                                            sub_jurisdiction=sub_jurisdiction, jurisdiction_type=jurisdiction_type, filing_speed_name='Routine')
                    line.sequence = sequence
                    # New order line for UCC Copy
                    if copies == 'yes' and ucc_service_wizard_id.service.name not in [FILE_UCC_1, FILE_UCC_3, FBN_FILING]:
                        line = order_id._create_order_line(UCC_COPY, jurisdiction=jurisdiction,
                                                search_term_id=search_term.id,
                                                sub_jurisdiction=sub_jurisdiction, jurisdiction_type=jurisdiction_type,
                                                filing_speed_name='Routine')
                        line.sequence = sequence + 1 # Ensure it is next to the previous service line
                    sequence += sequence_increment
            else:
                # No search term added by user. But search term and regarding will be created regardless
                search_term = self.create_search_term_and_regarding()
                line = order_id._create_order_line(ucc_service_wizard_id.service.name, jurisdiction=jurisdiction,
                                            search_term_id=search_term.id,
                                            sub_jurisdiction=sub_jurisdiction, jurisdiction_type=jurisdiction_type,
                                            filing_speed_name='Routine')
                line.sequence = sequence
                # New order line for UCC Copy
                if copies == 'yes':
                    line = order_id._create_order_line(UCC_COPY, jurisdiction=jurisdiction,
                                                search_term_id=search_term.id,
                                                sub_jurisdiction=sub_jurisdiction, jurisdiction_type=jurisdiction_type,
                                                filing_speed_name='Routine')
                    line.sequence = sequence + 1 # Ensure it is next to the previous service line
            sequence += sequence_increment

        # Check if addons are chosen or not
        if self.addon_selection_ids:
            # Loop through each selected addon
            for addon in self.addon_selection_ids:
                jurisdiction_ptav_id = self._get_jurisdiction(addon)
                if search_term_ids:
                    # Addon doesn't have a search term selected from UI
                    search_data = None
                    if addon.search_term:
                        search_data = search_term_ids.filtered(lambda term: term.search_term == addon.search_term)[:1] or None
                    search_term = self.create_search_term_and_regarding(search_data)
                    # Creating one order line per chosen addon, jurisdiction and search term
                    order_id._create_order_line(addon.add_on_name, jurisdiction=jurisdiction_ptav_id, search_term_id=search_term.id)
                else:
                    # No search term added by user. But search term and regarding will be created regardless
                    search_term = self.create_search_term_and_regarding()
                    order_id._create_order_line(addon.add_on_name, jurisdiction=jurisdiction_ptav_id,search_term_id=search_term.id)

    def _get_jurisdiction(self, addon):
        return addon.jurisdiction_ptav_id

    def action_previous(self):
        if self.wizard_id.ucc_selection_wizard_id.selection_type == 'manual':
            return self.wizard_id._navigate_add_service()
        return self.wizard_id._navigate_ucc_selection()

    def action_next(self):
        return self.wizard_id._navigate_configuration()

    def create_search_term_and_regarding(self, search_data=None):
        try:
            ucc_service_wizard = self.wizard_id.service_wizard_id

            search_term = self.env['search.term'].create({
                'name': search_data.search_term if search_data else None
            })
            self.env['search.term.regarding.info'].create({
                'search_term_id': search_term.id,
                'name': search_data.search_reference if search_data else None,
                'ucc_regarding_from_date': search_data.from_date if search_data else None,
                'ucc_regarding_through_date': search_data.through_date if search_data else None,
                'ucc_filing_type': ucc_service_wizard.filing_type if ucc_service_wizard.service.name in [FILE_UCC_1, FILE_UCC_3, FBN_FILING] else '',
                'copies': 'no' if ucc_service_wizard.service.name in [FILE_UCC_1, FILE_UCC_3, FBN_FILING] else ucc_service_wizard.copies,
                'timeframe': search_data.timeframe if search_data else None
            })
        except Exception as e:
            print("Error creating search term info:", e)
            traceback.print_exc()
        return search_term

class CgsOrderWizardUccAddonSelection(models.TransientModel):
    _name = 'cgs.order.wizard.ucc.addon.selection'
    _description = 'Object for individual addons within wizard'

    addon_wizard_id = fields.Many2one('cgs.order.wizard.ucc.addon')

    add_on_name = fields.Selection(selection=UCC_ADD_ONS_SELECTION, default='Certificate of Good Standing - on Search Term', readonly=False)

    search_term = fields.Selection(selection='_get_search_term_values')

    jurisdiction_ptav_id = fields.Many2one(comodel_name='product.template.attribute.value', string='Jurisdiction')

    order_line_created = fields.Boolean(default=False)

    def _get_search_term_values(self):
        return self._context.get('search_terms', [])

    @api.constrains('add_on_name')
    def _constrains_add_on_name(self):
        for record in self:
            if record.add_on_name:
                product_template = self.env['product.template'].search([
                    ('name', '=', record.add_on_name)
                ])
                if product_template._attribute_line_enabled('Jurisdiction') and not record.jurisdiction_ptav_id.id:
                    raise ValidationError('Please select jurisdiction for the selected add-on')
