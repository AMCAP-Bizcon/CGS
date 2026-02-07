odoo.define('cgs_fulfillment.form_controller', function (require) {
"use strict";

    const FormController = require('web.FormController');

    FormController.include({

        _getPagingInfo: function (state) {
            // Only display the pager if we are not on a new record.
            const pagingInfo = this.controlPanelProps?.action?.context?.forcePagingInfo;
            if (pagingInfo) {
                return Object.assign(pagingInfo, {
                    validate: this.saveChanges.bind(this),
                });
            }
            return this._super(...arguments);
        },
    });
});


