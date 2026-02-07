from odoo import models


class CustomImport(models.TransientModel):
    _inherit = 'base_import.import'


    def parse_preview(self,  options, count=10):
        # Call the original function to obtain records
        res = super(CustomImport, self).parse_preview(options=options, count=count)
        # Get the number of records
        file_length = res.get('file_length', False)
        options = res.get('options', False)

        # Adjust the Batch Limit based on the number of records. Reducing the batch size for even medium-sized files
        # could be useful for importing complex models:
        if file_length  <= 100:
            options['batch_limit'] = 50
        elif 100 < file_length <= 500:
            options['batch_limit'] = 500
        elif 500 < file_length <= 2000:
            options['batch_limit'] = 1000
        else:
            options['batch_limit'] = 2000
        # TODO: extend the feature to all models.
        if self.user_has_groups("base.group_system") and self.res_model == "sale.order":
            options["allow_disable_recompute"] = True
        return res

    def execute_import(self, fields, columns, options, dryrun=False):
        return super(
            CustomImport,
            self.with_context(__disable_recompute__=options.get("disable_recompute")),
        ).execute_import(fields, columns, options, dryrun)
