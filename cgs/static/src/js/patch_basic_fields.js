odoo.define('cgs.basic_fields', function (require) {
    "use strict";
    var BasicFields = require('web.basic_fields');

    //This removes the class names from CharCopyClipboard as they are not working correctly with our theme.
    //Old val: className: 'o_field_copy o_text_overflow',
    BasicFields.CharCopyClipboard.prototype.className = "";
})
