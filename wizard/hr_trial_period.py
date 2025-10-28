from odoo import models, fields, api
from datetime import date

class ExtendHRTrial(models.TransientModel):
    _name = 'hr.contract.trial.config.wizard'
    _description = 'Trial Config'

    new_date = fields.Date(
        string="Extend to Date",
        required=True
    )

    record_id = fields.Many2one(
        'hr.contract',
        string="Contract",
        required=True
    )


    def action_extend_date(self):
        """ Update the tp_len_date of the main record with the new date. """
        if self.new_date > self.record_id.tp_len_date:
            self.record_id.tp_len_date = self.new_date
            return {'type': 'ir.actions.act_window_close'}
        else:
            self.env['bus.bus']._sendone(self.env.user.partner_id, 'simple_notification', {
                'type': 'danger',
                'title': "Warning",
                'message': 'The Extended Date is before or the same as the current end of trial'
            })

    def action_toggle_state(self):
        """ Perform the actual toggle after confirmation. """
        if self.record_id:
            self.record_id.tp_status=False
        return {'type': 'ir.actions.act_window_close'}