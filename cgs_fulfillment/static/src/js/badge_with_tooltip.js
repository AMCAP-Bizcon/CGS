odoo.define('cgs_fulfillment.badge_with_tooltip', function (require) {
    'use strict';
    const registry = require('web.field_registry_owl');
    const basicFields = require('web.basic_fields_owl');
    class BadgeWithTooltip extends basicFields.FieldBadge {
        mounted() {
            super.mounted();
            this._setTooltip();
        }

        _setTooltip() {
            const tooltip = this.props.record?.data?.fulfillment_priority_tooltip;
            if (tooltip && this.el) {
                this.el.setAttribute('title', tooltip);
            }
        }
    }
    registry.add('badge_with_tooltip', BadgeWithTooltip);
    return BadgeWithTooltip;
});