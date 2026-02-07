odoo.define('cgs_order_wizard.custom_delete_confirm', function (require) {
    "use strict";

    var relational_fields = require('web.relational_fields');
    var core = require('web.core');
    var Dialog = require('web.Dialog');

    var _t = core._t;

    relational_fields.FieldOne2Many.include({
    _onRemoveRecord: function (ev) {
        var _super =  this._super.bind(this);
        if (this.attrs.confirmOnDelete) {
             Dialog.confirm(this, _t("Are you sure you want to delete this record?"), {
                 confirm_callback:  () => _super(ev),
             });
        } else {
            _super(ev);
        }
    },
    });
});
