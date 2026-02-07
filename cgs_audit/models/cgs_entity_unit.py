from odoo import models

class EntityUnit(models.Model):
    _inherit = 'cgs.entity.unit'

    def action_open_entity_tab(self):
        self.ensure_one()
        menu_id = self.env.context.get('menu_id', 'cgs_entity.cgs_entity_menu_root')
        menu_id = self.env.ref(menu_id, raise_if_not_found=False)
        menu_query = ''
        if menu_id:
            menu_query = f'menu_id={menu_id.id}&'
        return {
            'type': 'ir.actions.act_url',
            'target': 'new',
            'url': f'/web#{menu_query}id={self.entity_id.id}&model=cgs.entity&view_type=form'
        }