from email.policy import default
from importlib.util import source_hash

from odoo import models, fields, api, exceptions
from datetime import datetime,date, timedelta
import logging
import calendar
_logger = logging.getLogger(__name__)


class HrEmployeeTransfer(models.Model):
    _name = 'hr.employee.transfer'
    _description = 'Employee Transfer'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Transfer Reference', required=True, copy=False, default=lambda self: 'New',
                       readonly=True)
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True)
    source_company_id = fields.Many2one(related='employee_id.company_id', string='Source Company', readonly=True)
    old_branch = fields.Char(string='Previous Branch')
    old_Pos = fields.Char(string='Previous Position')
    old_Dep = fields.Char(string='Previous Department')
    target_company_id = fields.Many2one('res.company', string='Target Company',
                                        required=True)
    dest_dep = fields.Many2one('hr.department', string='New Department')
    dest_pos = fields.Many2one('hr.job', string='New Position')
    effective_date = fields.Date(string='Effective Date', required=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('waiting_approval', 'Waiting Approval'),
        ('first_approval', 'Branch Approved'),
        ('approved', 'Approved'),
        ('executed', 'Executed'),
        ('rejected', 'Rejected'),
    ], default='draft', string='Status', track_visibility='onchange')
    creator_user_id = fields.Many2one(
        'res.users', string='Created By', default=lambda self: self.env.user, readonly=True)
    branch_approver_user_id = fields.Many2one(
        'res.users', string='Branch Approve By', readonly=True)

    approver_user_id = fields.Many2one(
        'res.users', string='HR Approve By', readonly=True)
    rejected_user_id = fields.Many2one(
        'res.users', string='Rejected By', readonly=True)

    submitted = fields.Boolean(default=False)
    branch_approve = fields.Boolean(default=False)
    hr_approve = fields.Boolean(default=False)
    invisible_btn = fields.Boolean(default=False)
    @api.model
    def create(self, vals):
        if vals.get('name', 'New') == 'New':
            vals['name'] = self.env['ir.sequence'].next_by_code('hr.employee.transfer') or 'New'
        return super(HrEmployeeTransfer, self).create(vals)

    def action_submit(self):
        for record in self:
            record.old_branch = record.source_company_id.name
            record.old_Pos = record.employee_id.job_id.name
            record.old_Dep = record.employee_id.department_id.name
            record.state = 'waiting_approval'
            record.submitted = True
            _logger.info(f"{record.employee_id.work_contact_id.id}")

    def execute_transfer(self):
        """Execute transfers whose effective_date is today or earlier."""
        today = date.today()
        transfers = self.search([('state', '=', 'approved'), ('effective_date', '<=', today)])
        for transfer in transfers:
            # Update employee details
            transfer.employee_id.write({
                'company_id': transfer.target_company_id.id,
                'department_id': transfer.dest_dep.id,
                'job_id': transfer.dest_pos.id,
            })
            # Update the active contract with new details and log a message
            active_contract = self.env['hr.contract'].search([
                ('employee_id', '=', transfer.employee_id.id)
            ], limit=1)
            if active_contract:
                # Update contract details
                active_contract.write({
                    'company_id': transfer.target_company_id.id,
                    'department_id': transfer.dest_dep.id,
                    'job_id': transfer.dest_pos.id,
                })

                # Post a tracking message in the chatter
                message = (
                    f"Contract updated due to transfer:\n"
                    f"- New Company: {transfer.target_company_id.name}\n"
                    f"- Effective Date: {transfer.effective_date}"
                )
                active_contract.message_post(body=message, subtype_id=self.env.ref('mail.mt_note').id)

            # update partner
            partner = self.env['res.partner'].search([
                ('id', '=', transfer.employee_id.work_contact_id.id)
            ], limit=1)

            if partner:
                # Update contract details
                partner.write({
                    'company_id': transfer.target_company_id.id
                })

            # update resume
            last_resume = self.env['hr.resume.line'].search([
                ('employee_id', '=', transfer.employee_id.id)], order='create_date desc', limit=1)

            if last_resume:
                date_start = last_resume.date_start
                date_end = transfer.effective_date
                if date_start >= date_end:
                    date_end = date_start + timedelta(days=1)
                else:
                    date_end = date_end - timedelta(days=1)
                # Edit the last resume (e.g., update it to reflect the new company or position)
                last_resume.write({
                    'date_end': date_end
                })

            # Update Payslip
            start, end = self.get_month_range(transfer.effective_date)
            current_payslip = self.env['hr.payslip'].search([('employee_id', '=', transfer.employee_id.id),
                                                             ('date_to', '=', end),
                                                             ('date_from', '=', start)])
            current_payslip.write({
                'company_id': transfer.target_company_id.id
            })

            # Add a new resume for the transferred employee
            self.env['hr.resume.line'].create({
                'employee_id': transfer.employee_id.id,
                'line_type_id': 1,
                'name': transfer.target_company_id.name,
                'date_start': transfer.effective_date,
                'description': transfer.dest_pos.name
            })

            # Update state to executed
            transfer.state = 'executed'


    def action_approve(self):
        for record in self:
            if(not record.branch_approve):
                if (record.dest_dep):
                    if (record.dest_pos):
                        record.state = 'first_approval'
                        record.branch_approver_user_id = self.env.user
                        record.branch_approve = True
                    else:
                        raise exceptions.ValidationError("Fill Job Position")
                else:
                    raise exceptions.ValidationError("Fill Department")
            else:
                record.hr_approve = True
                record.invisible_btn = True
                record.state = 'approved'
                record.approver_user_id = self.env.user
                record.execute_transfer()

    def action_reject(self):
        for record in self:
            record.rejected_user_id = self.env.user
            record.old_branch = record.source_company_id.name
            record.state = 'rejected'
            record.invisible_btn = True

    def get_month_range(self, given_date):
        if isinstance(given_date, str):
            given_date = datetime.strptime(given_date, "%Y-%m-%d").date()

        first_day = given_date.replace(day=1)
        last_day = date(given_date.year, given_date.month, calendar.monthrange(given_date.year, given_date.month)[1])
        return first_day, last_day
