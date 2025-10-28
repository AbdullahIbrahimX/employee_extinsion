from odoo import models, fields, api


class HrCompanyManager(models.Model):
    _name = 'hr.company.manager'
    _description = 'Company Manager'
    _inherit = 'mail.thread'

    company_id = fields.Many2one('res.company', string='Company', required=True)
    manager_id = fields.Many2one('hr.employee', string='Manager', required=True,tracking=True)
    create_date = fields.Datetime(string='Created On', readonly=True)
    write_date = fields.Datetime(string='Last Updated On', readonly=True)

    @api.model
    def create(self, vals):
        res = super().create(vals)
        # self.env['hr.employee'].update_employee_managers()
        return res

    def write(self, vals):
        res = super().write(vals)
        # self.env['hr.employee'].update_employee_managers()
        return res


class HrDepartmentManager(models.Model):
    _name = 'hr.department.manager'
    _description = 'Department Manager'
    _inherit = 'mail.thread'

    company_id = fields.Many2one('res.company', string='Company', required=True)
    department_id = fields.Many2one('hr.department', string='Department', required=True)
    manager_id = fields.Many2one('hr.employee', string='Manager', required=True, tracking=True)
    create_date = fields.Datetime(string='Created On', readonly=True)
    write_date = fields.Datetime(string='Last Updated On', readonly=True)


    @api.model
    def create(self, vals):
        res = super().create(vals)
        # self.env['hr.employee'].update_employee_managers()
        return res

    def write(self, vals):
        res = super().write(vals)
        # self.env['hr.employee'].update_employee_managers()
        return res
