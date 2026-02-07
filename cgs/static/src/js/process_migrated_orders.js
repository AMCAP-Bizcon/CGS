odoo.define('cgs.cgs_order_process_migrated_wizard', function(require) {
    "use strict";

    const rpc = require('web.rpc');
    const BasicView = require('web.BasicView');

    BasicView.include({
        init: function (viewInfo, params) {
            this._super(viewInfo, params);
            if (params.modelName === 'cgs.order.process.migrated.wizard') {
                this.active_ids = params.context.active_ids
                $(document).off('click', '.o_action_process_migrated_orders');
                $(document).on('click', '.o_action_process_migrated_orders', this.processOrders.bind(this))
            }
        },
        processOrders: function (opts, kwargs={}) {
            const self = this;
            console.log("*** onrunprocess ***")

            $.blockUI({
                message: 'Processing...',
                overlayCSS: {
                    opacity: 0.5
                }
            });
            $(document.body).addClass('o_ui_blocked');

            const processParams = {
                processState: {
                    batch: 1,
                    active_ids: this.active_ids,
                    batch_size: Number($('input[name="batch_size"]').val()) || 1,
                    bypass_external_integrations: $('div[name="bypass_external_integrations"]')[0].getElementsByTagName('input')[0].checked,
                    keep_order_date: $('div[name="keep_order_date"]')[0].getElementsByTagName('input')[0].checked,
                    force_fully_invoiced: $('div[name="force_fully_invoiced"]')[0].getElementsByTagName('input')[0].checked,
                    force_fulfillment_complete: $('div[name="force_fulfillment_complete"]')[0].getElementsByTagName('input')[0].checked
                }
            };
            this._batchedProcess(opts, [this.id], processParams).finally(function () {
                $(document.body).removeClass('o_ui_blocked');
                $.unblockUI();
                const action = {
                    type: 'ir.actions.act_window_close'
                }
                self.model.trigger_up("do_action", {action: action});
            });
        },
        _batchedProcess: function (opts, args, kwargs) {
            console.log("*** batchedProcess ***")
            var self = this

            $.blockUI({message: `Processing Batch ${kwargs.processState.batch}...`})

            let results = rpc.query({
                model: 'cgs.order.process.migrated.wizard',
                method: 'batch_process',
                args: [this.id],
                kwargs: kwargs
            }).then(function (results) {
                console.log(`*** next batch ${results.batch} ***`);
                if (results.done) {
                    console.log(`*** done with batches ***`)
                    return results;  // we're done
                }
                return self._batchedProcess(
                    opts, [self.id], {processState: results}
                );
            });
            console.log("out");
            return results;
        },
    });
});
