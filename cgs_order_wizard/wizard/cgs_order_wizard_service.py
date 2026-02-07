from odoo import fields, models, api
from odoo.addons.cgs_order_wizard.const import CERTIFIED_STATE_UCC_SEARCH, CERTIFIED_UCC_TAX_LINES, PLAIN_STATE_UCC_SEARCH, FILE_UCC_1, FILE_UCC_3, FBN_SEARCH, FBN_FILING, FILING_TYPE_SELECTION
from odoo.addons.cgs.const import UCC_ADDONS
from odoo.exceptions import ValidationError



class CgsOrderWizardAddService(models.TransientModel):
    _name = 'cgs.order.wizard.service'
    _inherit = 'cgs.order.wizard.base'
    _description = 'Add service'

    state = fields.Selection(default='services')
    service = fields.Many2one('product.template', string='Service',
                                domain=lambda self: self.filter_for_ucc_products()
                              )
    filing_type = fields.Selection(selection=FILING_TYPE_SELECTION)
    copies = fields.Selection(selection=[('yes', 'With copies'), ('no', 'Without copies')], default='yes', required=True)
    show_copies = fields.Boolean(default=False, store=True)
    show_filing_type = fields.Boolean(default=False, store=True)
    disable_copies = fields.Boolean(default=False, store=True)
    search_term_ids = fields.One2many('cgs.order.wizard.search.terms',"wizard_service_id", tracking=True)
    attribute_combination_ids = fields.One2many('cgs.order.wizard.ucc.jurisdiction', "wizard_service_id", tracking=True)

    def filter_for_ucc_products(self):
        ucc_product_templates = self.env['product.template'].get_ucc_products()
        return [('id', 'in', ucc_product_templates.ids)]
    @api.onchange('service')
    def onchange_service(self):
        if self.service.name in [FILE_UCC_1, FILE_UCC_3, FBN_FILING]:
            self.show_filing_type = True
            self.show_copies = False
        else:
            self.show_copies = True
            self.show_filing_type = False

    def action_next(self):
        search_terms = []
        if len(self.search_term_ids) > 0:
            if not any(search_term.search_term for search_term in self.search_term_ids):
                raise ValidationError('Please add at least one search term')

        if not self.attribute_combination_ids:
            raise ValidationError('Please select at least one jurisdiction')

        for search_term in self.search_term_ids:
            search_terms.append((search_term.search_term, search_term.search_term))
        context = {'search_terms': search_terms, 'default_wizard_id': self.wizard_id.id}
        return self.wizard_id._navigate_ucc_addons(context)

    def action_previous(self):
        return self.wizard_id._navigate_ucc_selection()

