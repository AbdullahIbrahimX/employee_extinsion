/** @odoo-module **/

import { registry } from '@web/core/registry';
import { ConfirmationDialog } from '@web/core/confirmation_dialog/confirmation_dialog';

function showInfoDialog(env, action ) {
    const { title, message } = action.params || {};

    env.services.dialog.add(ConfirmationDialog, {
        title: title || "Information",
        body: message || "No message provided.",
        confirmLabel: "OK",
        cancelLabel: '',  // No Cancel button

        confirm: () => {
            // ✅ This will reload the current view
            env.services.action.doAction('reload');
        },

    });

    // Nothing to do or render
    return Promise.resolve();
}

registry.category('actions').add('show_dialog', showInfoDialog);