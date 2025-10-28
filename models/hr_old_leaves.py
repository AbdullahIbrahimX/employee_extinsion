from odoo import models, fields, api
from days360 import  days360_US
from datetime import  timedelta

class hr_old_leave(models.Model):
    _name = 'hr.oldleave'
    _description = "HR Old Leave"

    is_settlemnt = fields.Boolean()
    is_first_year = fields.Boolean()
    start_date = fields.Date()
    end_date = fields.Date()
    total_days = fields.Float(compute='_compute_total_day',)
    # vacation_salary = fields.Monetary()
    # prev_salary = fields.Monetary()
    # emp_id = fields.One2many('hr.employee', string='Employee')


    def _compute_total_day(self):
        total_days = 0

        for records in self:
            vac_days = 21#records.emp_id.contract_id.x_contract_vcation_type
            total_days = (records.end_date - records.start_date).days + 1
            if records.is_settlemnt:
                date_diff = abs(days360_US(records.start_date, records.end_date))
                total_days = date_diff * vac_days / 330
                if records.is_first_year:
                    date_after_one_year = records.start_date + timedelta(days=365)
                    date_after_one_day = date_after_one_year + timedelta(days=1)

                    date_diff = abs(days360_US(date_after_one_day, records.end_date))
                    total_days = (date_diff * vac_days / 330) + vac_days
            records.total_days = total_days


class hr_old_leaves(models.Model):
    _name = 'hr.oldleaves'
    _description = "HR Old Leaves"

    emp_id = fields.Many2one('hr.employee', 'Employee')
    old_leave = fields.Many2many('hr.oldleave', string='Old Leaves')
