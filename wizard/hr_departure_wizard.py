# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from datetime import datetime, date
import calendar
from odoo import api, fields, models


class HrDepartureWizard(models.TransientModel):
    _inherit = 'hr.departure.wizard'

    cancel_payslip = fields.Boolean("Archive Employee This Month Payslip", default=True,
                                    help="Remove employee payslip from the batch")

    def action_register_departure(self):
        super(HrDepartureWizard, self).action_register_departure()
        if self.cancel_payslip:
            all_payslips = self.env['hr.payslip'].search([('employee_id', '=', self.employee_id.id),
                                                             ('state', '=', 'draft')])
            #
            # for slip in all_payslips:
            #     slip.write({'active': False})

    def get_month_range(self, given_date):
        if isinstance(given_date, str):
            given_date = datetime.strptime(given_date, "%Y-%m-%d").date()

        first_day = given_date.replace(day=1)
        last_day = date(given_date.year, given_date.month, calendar.monthrange(given_date.year, given_date.month)[1])
        return first_day, last_day
