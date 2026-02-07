odoo.define('cgs_custom_import.CustomImportWidget', function (require) {
    "use strict";

    const DataImport = require('base_import.import').DataImport;

    // Override the DataImport class
    DataImport.include({
        onpreview_success: function (event, from, to, result) {
            // Call the original `onpreview_success` function to maintain existing behavior
            this._super(event, from, to, result);
            this.$('.o_import_batch').removeClass('d-none');
            this.$('.o_import_batch_alert').toggleClass('d-none', !result.batch);

            // Set the input batch_limit
            var batch_limit = result.options && result.options.batch_limit > 0 ? result.options.batch_limit : 2000
            this.$('#oe_import_batch_limit').val(batch_limit);

            // Add file length as a tooltip for the batch limit input
            if (result.file_length) {
                this.$('#oe_import_batch_limit')
                    .attr('title', `File length: ${result.file_length}`)
                    .tooltip({ trigger: 'hover' });
            }
            this.$('.oe_import_allow_disable_recompute').toggleClass('d-none', !result.options.allow_disable_recompute);
        },
        
        import_options: function () {
            let options = this._super.apply(this, arguments);
            options.disable_recompute = this.$("input#oe_import_disable_recompute").prop("checked");
            return options;
        },
    });
});