
from odoo import models, fields, api

class HrFileEmpExt(models.Model):
    _inherit = 'hr.employee'
    contract_status = fields.Selection(related='contract_id.state', string='Contract Status', readonly=True, store=True)
    certificate = fields.Selection(
        selection_add=[('high_school', 'High School'), ('diploma', 'Diploma'), ('graduate',)])
    manual_update_manager = fields.Boolean(string="Manual Update Manager", store=True)
    selected_bank_name = fields.Char(string="Bank Name", compute="_get_bank_name", readonly=True)
    # company_shortcut_name = fields.Char(
    #     string="Company Shortcut",
    #     related="company_id.shortcut_name",  # Reference the related field
    # )

    @api.model
    def create(self, vals):
        """Override create method to automatically assign manager based on department and company."""
        # Create the employee record
        employee = super().create(vals)

        # Now, assign the correct manager based on the department and company
        # self._assign_manager(employee)

        return employee

    def write(self, vals):
        """Override write method to update manager when employee is updated."""
        # Update the employee record
        result = super().write(vals)

        # Reassign the manager after the update, in case the department or company changed
        # for employee in self:
        #     if not employee.manual_update_manager:
        #         self._assign_manager(employee)

        return result



    def _assign_manager(self, employee):
        """Assign the correct manager based on the department and company of the employee."""
        if employee.department_id:
            # Check if there is a manager for the department
            department_manager = self.env['hr.department.manager'].search([
                ('department_id', '=', employee.department_id.id)], limit=1)
        #
        #     if department_manager:
        #         employee.parent_id = department_manager.manager_id
        #     else:
        #         # If no department manager, check the company manager
        #         if employee.company_id:
        #             company_manager = self.env['hr.company.manager'].search([
        #                 ('company_id', '=', employee.company_id.id)], limit=1)
        #
        #             if company_manager:
        #                 employee.parent_id = company_manager.manager_id
        #             else:
        #                 # If no manager at all, set parent_id to False
        #                 employee.parent_id = False
        # else:
        #     # If no department, check the company for a manager
        #     if employee.company_id:
        #         company_manager = self.env['hr.company.manager'].search([
        #             ('company_id', '=', employee.company_id.id)], limit=1)
        #
        #         if company_manager:
        #             employee.parent_id = company_manager.manager_id
        #         else:
        #             # If no manager at all, set parent_id to False
        #             employee.parent_id = False

    @api.model
    def update_employee_managers(self):
        """Update the manager for all employees based on department and company hierarchy."""
        employees = self.search([])
        # for employee in employees:
        #     if not employee.manual_update_manager:
        #         self._assign_manager(employee)

    @api.depends('bank_account_id')
    def _get_bank_name(self):
        for record in self:
            if record.bank_account_id:
                record.selected_bank_name = record.bank_account_id.bank_name
            else:
                record.selected_bank_name = ""
