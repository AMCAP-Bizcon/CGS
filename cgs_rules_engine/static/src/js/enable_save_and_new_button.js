odoo.define("cgs.keep_node_context_on_save_and_new", function (require) {
    "use strict";
    const FieldMany2One = require('web.relational_fields').FieldMany2One;

    FieldMany2One.include({
        _createContext: function () {
            const res = this._super.apply(this, arguments);
            try {
                // Ensure the context from the node does not get lost.
                if (this.attrs?.context) {
                    return {
                        ...this.record.getContext({additionalContext: this.attrs.context}),
                        ...res
                    };
                }
            } catch (error) {
                console.error('Error in _createContext:', error);
            }
            return res;
        },
    });
});