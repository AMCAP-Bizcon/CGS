from odoo import fields, models


class CgsOrderAssignProject(models.TransientModel):
    _name = 'cgs.order.assign.project'
    _description = 'Assign Project'

    project_id = fields.Many2one('cgs.project', string='Project', required=True)

    def action_assign_project(self):

        selected_orders = self.env['sale.order'].browse(
            self._context.get('active_ids', [])
        )
        for order in selected_orders:
            order.update({"project_id": self.project_id.id})

        return {'type': 'ir.actions.act_window_close'}