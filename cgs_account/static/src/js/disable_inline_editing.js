odoo.define('cgs_account.FormController', function (require) {
    "use strict";
    const FormController = require('web.FormController');

    FormController.include({
        _onQuickEdit: function (ev) {
            if (ev.target.mode === 'readonly' && ev?.target?.record?.context?.['force_disable_inline_editing']) {
                ev.stopPropagation();
                return;
            }
            return this._super.apply(this, arguments);
        },
    });
});

