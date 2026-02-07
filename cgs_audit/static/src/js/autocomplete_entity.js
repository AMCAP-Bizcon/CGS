odoo.define('cgs_audit.autocomplete_entity', function (require) {
    "use strict";

    const fieldRegistry = require('web.field_registry');
    const AbstractField = require('web.AbstractField');
    const rpc = require('web.rpc');

    const AutocompleteEntity = AbstractField.extend({
        supportedFieldTypes: ['char'],

        events: {
            'input input': '_onInput',
            'blur input': '_onBlur',
            'click input': '_onClick',
        },

        init: function () {
            this._super.apply(this, arguments);
            this.entityList = [];
            this.lastTypedValue = '';

            this._debouncedClearEntity = _.debounce(this._clearEntityId.bind(this), 300);
        },

        _render: function () {
            this.$input = $('<input type="text" class="o_input"/>');
            this.$input.val(this.value || '');
            this.$el.empty().append(this.$input);
        },

        _onInput: function (e) {
            const val = e.target.value;
            this.lastTypedValue = val;
            this._searchEntities(val);        // No debounce here
        },

        _onClick: function () {
            const val = this.$input.val();
            this._searchEntities(val || '');
        },

        _onBlur: function () {
            setTimeout(() => {
                if (!this.value || this.value !== this.lastTypedValue) {
                    this._setValue(this.lastTypedValue);
                    this.trigger_up('field_changed', {
                        dataPointID: this.dataPointID,
                        changes: {
                            entity_id: false,
                            entity_name: this.lastTypedValue,
                        },
                    });
                }
                this._clearDropdown();
            }, 200);
        },

        _clearEntityId: function (typedValue) {
            this.trigger_up('field_changed', {
                dataPointID: this.dataPointID,
                changes: {
                    entity_id: false,
                    entity_name: typedValue,
                },
            });
        },

        _searchEntities: function (query) {
            const domain = [['account_id', '=', this.record.data.account_id.data.id]];
            rpc.query({
                model: 'cgs.entity',
                method: 'name_search',
                args: [query, domain, 'ilike', 10],
            }).then(results => {
                this._renderDropdown(results);
            });
        },

        _renderDropdown: function (results) {
            this._clearDropdown();
            if (!results.length) return;

            const $dropdown = $('<div/>', {
                class: 'o-autocomplete--dropdown dropdown-menu show',
                css: {
                    position: 'absolute',
                    top: this.$input.outerHeight(),
                    left: 0,
                    right: 0,
                    zIndex: 1001,
                },
            });

            results.forEach(([id, name]) => {
                const $item = $('<a/>', {
                    href: '#',
                    class: 'dropdown-item',
                    text: name,
                });

                $item.on('mousedown', (e) => {
                    e.preventDefault();
                });

                $item.on('click', () => {
                    this.$input.val(name);
                    this.value = id;

                    this.lastTypedValue = name;
                    this._getEntityDetails(id).then(entityData => {
                        this.trigger_up('field_changed', {
                            dataPointID: this.dataPointID,
                            changes: {
                                entity_id: {
                                    id: id,
                                    display_name: name,
                                },
                                entity_name: name,
                                entity_type: entityData.entity_type,
                            },
                        });

                        this._clearDropdown();
                    });
                });

                $dropdown.append($item);
            });

            this.$el.css('position', 'relative');
            this.$el.append($dropdown);
            this._$dropdown = $dropdown;
        },

        _getEntityDetails: function (entityId) {
            return rpc.query({
                model: 'cgs.entity',
                method: 'read',
                args: [[entityId], ['id', 'entity_type']],
            }).then(entityData => entityData[0]);
        },

        _clearDropdown: function () {
            if (this._$dropdown) {
                this._$dropdown.remove();
                this._$dropdown = null;
            }
        },
    });

    fieldRegistry.add('autocomplete_entity', AutocompleteEntity);
    return AutocompleteEntity;
});
