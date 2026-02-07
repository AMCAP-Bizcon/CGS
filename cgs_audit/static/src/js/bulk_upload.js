odoo.define('cgs_audit.bulk_upload', function (require) {
    const FormController = require('web.FormController');

    FormController.include({
        _onFieldChanged: function (event) {
            this._super(...arguments);
            const allowedModels = [
                'cgs.order.wizard.audit.selection',
                'cgs.order.wizard.ucc.selection'
            ];

            if (!allowedModels.includes(this.modelName)) {
                return;
            }
            if (event.data.changes.file_upload) {
            this.saveRecord().then(() => {
                    const record = this.model.get(this.handle)
                    const recordId = record.res_id;
                    if (!recordId) {
                        return;
                    }

                    this._rpc({
                        model: this.modelName,
                        method: 'action_upload_file',
                        args: [[recordId]],
                    }).then((result) => {
                        this.reload()
                    });
                });
            }
        },
    });
});