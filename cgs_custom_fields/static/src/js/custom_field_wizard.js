odoo.define('cgs_custom_fields.custom_field_wizard', function (require) {
    'use strict';

    const fieldRegistry = require('web.field_registry');
    const FieldMany2One = require('web.relational_fields').FieldMany2One;

    const CustomFieldDropdown = FieldMany2One.extend({
        events: Object.assign({}, FieldMany2One.prototype.events, {
            'click .o_input': '_onClickDropdown',
        }),

        _onClickDropdown: function () {
            if (this.mode !== 'edit') return;

            const fieldId = this.recordData.field_id;
            if (!fieldId) return;

            const parentLineId = this.recordData.parent_line_id;
            let parentOptionId = false;

            if (parentLineId) {
                const parentLine = this.record.data.line_ids.data.find(
                    d => d.res_id === parentLineId
                );
                parentOptionId = parentLine && parentLine.data.value_selection && parentLine.data.value_selection[0];
            }

            const dynamicDomain = [
                ['field_id', '=', fieldId],
                parentOptionId
                    ? ['parent_option_id', '=', parentOptionId]
                    : ['parent_option_id', '=', false]
            ];

            this.field.domain = dynamicDomain;

            this.$('.o_input').focus().keydown();
        },
    });

    fieldRegistry.add('dropdown_loader', CustomFieldDropdown);
});
