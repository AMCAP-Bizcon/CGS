/** @odoo-module **/

import {registerClassPatchModel, registerFieldPatchModel} from '@mail/model/model_core';
import {attr} from '@mail/model/model_field';

registerClassPatchModel('mail.message', 'cgs_rules_engine/static/src/js/message_patch.js', {
    /**
     * @override
     */
    convertData(data) {
        const data2 = this._super(data);
        if ('email_to' in data) {
            data2.email_to = data.email_to;
        }
        if ('email_cc' in data) {
            data2.email_cc = data.email_cc;
        }
        return data2;
    },
});
registerFieldPatchModel('mail.message', 'cgs_rules_engine/static/src/js/message_patch.js', {
    email_to: attr({ default: '' }),
    email_cc: attr({ default: '' }),
});
