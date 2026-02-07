odoo.define('cgs_fulfillment.custom_stage_confirm', function (require) {
    "use strict";

    //require the module to modify:
    var relational_fields = require('web.relational_fields');

    var core = require('web.core');
    var Dialog = require('web.Dialog');

    var _t = core._t;

    //override the method:
    relational_fields.FieldStatus.include({
        /**
         * Called when on status stage is clicked -> sets the field value.
         * @private
         * @param {MouseEvent} e
         */
        _onClickStage: function (e) {
            if (this.mode === "readonly") {
                return
            }
            var self = this;
            var newValue = $(e.currentTarget).data("value");

            // Access 'automation_status' field of the cgs_fulfillment_workflow's record,
            let record = this.record;
            let automation_status = record["data"]["automation_status"] ?? "none";

            function updateValue() {
                self._setValue(newValue);
            }

            if (newValue === "cancelled") {
                if (automation_status === "none" || automation_status === "error") {
                    Dialog.confirm(this, _t("Are you sure you want to cancel this fulfillment?"), {
                        confirm_callback: updateValue,
                    });
                }
                else {
                    Dialog.alert(this, _t("This fulfillment cannot be cancelled"));
                }
            }
            else {
                updateValue();
            }

        },
    });
});