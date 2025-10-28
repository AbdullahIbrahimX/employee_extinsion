from email.policy import default

from odoo.addons.test_convert.tests.test_env import record
from odoo.exceptions import ValidationError
from odoo.modules.module import get_module_resource
from odoo import models, fields, api
import xlsxwriter
from xlsxwriter.utility import xl_col_to_name
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

import openpyxl
import io
import base64
import xlrd


class HrPayslipRemarks(models.Model):
    _name = "hr.payslip.line.remarks"
    _description = "Adjustments Remarks"

    rule_name = fields.Char(string='Salary Rule')
    amount = fields.Float(string='Amount')
    remarks = fields.Char(string='Remarks')
    payslip_id = fields.Integer()


class HrPayslipRuleExt(models.Model):
    _inherit = 'hr.salary.rule'

    rule_type = fields.Selection([
        ('default', 'Default'),
        ('amount', 'Amount'),
        ('days', 'Days'),
        ('hours', 'Hours')
    ], default='default', string='Rule Type')


class HrPayrollStructureExt(models.Model):
    _inherit = 'hr.payroll.structure'

    payment_method = fields.Selection([
        ('bank', 'BANK'),
        ('cash', 'CASH')
    ], default='bank', string='Payment Method')


class HrPayslipExt(models.Model):
    _inherit = 'hr.payslip'

    select_rule = fields.Many2one('hr.salary.rule',
                                  string='Salary Rule', index=True,
                                  help="Choose Hr Salary Rule",
                                  domain=[('rule_type', '!=', 'default')])
    Amount = fields.Float(string="Amount")
    label_type = fields.Char(string="Amount Type", default="-", readonly=True)
    remarks_note = fields.Char(string="Remarks")
    remarks = fields.One2many('hr.payslip.line.remarks', inverse_name=None, string="Remarks",
                              compute="retrieve_remarks")

    barcode = fields.Char(
        string="Badge ID",
        related="employee_id.barcode",  # Path to the field in the related model
        store=True  # Optional: makes it searchable, filterable, and sortable
    )

    @api.onchange("select_rule")
    def selection_rule_change(self):
        for record in self:
            record.label_type = record.select_rule.rule_type
            record.Amount = 0

    def retrieve_remarks(self):
        for record in self:
            remarks = record.env['hr.payslip.line.remarks'].search([
                ('payslip_id', '=', record.id)
            ])
            record.remarks = remarks

    def add_manual_adjustment(self):
        for record in self:
            description = record.select_rule.name
            code = record.select_rule.code
            type = record.select_rule.rule_type
            amount = record.Amount

            existing_code = record.env['hr.payslip.input'].search([
                ('payslip_id', '=', record.id),  # The model you want the external ID for
                ('code', '=', 'VAC')  # The ID of the record
            ], limit=1)

            if existing_code:
                record.select_rule = None
                record.Amount = 0
                record.remarks_note = ""
                raise ValidationError('The Employee is on Vacation')

            if type == 'days':
                existing_code = record.env['hr.payslip.worked.days'].search([
                    ('payslip_id', '=', record.id),  # The model you want the external ID for
                    ('code', '=', code)  # The ID of the record
                ], limit=1)

                if existing_code:
                    new_no_of_days = existing_code.number_of_days + amount
                    existing_code.write({
                        'number_of_days': new_no_of_days
                    })
                else:
                    self.env['hr.payslip.worked.days'].create({
                        'code': code,
                        'name': description,
                        'number_of_days': amount,
                        'number_of_hours': 0,
                        'contract_id': record.contract_id.id,
                        'payslip_id': record.id,
                        'sequence': 10,
                    })
            elif type == 'hours':
                existing_code = record.env['hr.payslip.worked.days'].search([
                    ('payslip_id', '=', record.id),  # The model you want the external ID for
                    ('code', '=', code)  # The ID of the record
                ], limit=1)

                if existing_code:
                    new_number_of_hours = existing_code.number_of_hours + amount
                    existing_code.write({
                        'number_of_hours': new_number_of_hours
                    })
                else:
                    self.env['hr.payslip.worked.days'].create({
                        'code': code,
                        'name': description,
                        'number_of_days': 0,
                        'number_of_hours': amount,
                        'contract_id': record.contract_id.id,
                        'payslip_id': record.id,
                        'sequence': 10,
                    })
            elif type == 'amount':
                existing_code = record.env['hr.payslip.input'].search([
                    ('payslip_id', '=', record.id),  # The model you want the external ID for
                    ('code', '=', code)  # The ID of the record
                ], limit=1)

                if existing_code:
                    new_amount = existing_code.amount + amount
                    existing_code.write({
                        'amount': new_amount
                    })
                else:
                    self.env['hr.payslip.input'].create({
                        'code': code,
                        'name': description,
                        'amount': amount,
                        'date_to': record.date_to,
                        'date_from': record.date_from,
                        'contract_id': record.contract_id.id,
                        'payslip_id': record.id,
                        'sequence': 10,
                    })

            if record.remarks_note:
                self.env['hr.payslip.line.remarks'].create({
                    'remarks': record.remarks_note,
                    'rule_name': description,
                    'amount': amount,
                    'payslip_id': record.id,
                })

            record.select_rule = None
            record.Amount = 0
            record.remarks_note = ""
            record.action_compute_sheet()

    def vacation_payslip(self):
        for record in self:
            existing_code = record.env['hr.payslip.input'].search([
                ('payslip_id', '=', record.id),  # The model you want the external ID for
                ('code', '=', 'VAC')  # The ID of the record
            ], limit=1)

            if not existing_code:
                self.env['hr.payslip.input'].create({
                    'code': 'VAC',
                    'name': 'On Vacation',
                    'amount': 0,
                    'date_to': record.date_to,
                    'date_from': record.date_from,
                    'contract_id': record.contract_id.id,
                    'payslip_id': record.id,
                    'sequence': 10,
                })
                amount_codes = record.env['hr.salary.rule'].search([
                    ('rule_type', '=', 'amount'),
                ])
                days_codes = record.env['hr.salary.rule'].search([
                    '|', ('rule_type', '=', 'days'), ('rule_type', '=', 'hours')
                ])

                msg = 'These Adjustments have been removed:\n'
                found_adjustments = False
                for code in amount_codes:
                    existing_code = record.env['hr.payslip.input'].search([
                        ('payslip_id', '=', record.id),  # The model you want the external ID for
                        ('code', '=', code.code)  # The ID of the record
                    ], limit=1)

                    if existing_code:
                        found_adjustments = True
                        msg += existing_code.name + ' : ' + str(existing_code.amount) + '\n'
                        existing_code.unlink()

                for code in days_codes:
                    existing_code = record.env['hr.payslip.worked.days'].search([
                        ('payslip_id', '=', record.id),  # The model you want the external ID for
                        ('code', '=', code.code)  # The ID of the record
                    ], limit=1)

                    if existing_code:
                        found_adjustments = True
                        if code.rule_type == 'days':
                            msg += existing_code.name + ' : ' + str(existing_code.number_of_days) + 'Days \n'
                        else:
                            msg += existing_code.name + ' : ' + str(existing_code.number_of_hours) + 'Hours \n'
                        existing_code.unlink()
                self.env['hr.payslip.worked.days'].create({
                    'code': 'LDDED',
                    'name': 'Leave Days',
                    'number_of_days': 30,
                    'number_of_hours': 0,
                    'contract_id': record.contract_id.id,
                    'payslip_id': record.id,
                    'sequence': 10,
                })
                if found_adjustments:
                    record.action_compute_sheet()
                    return {
                        'type': 'ir.actions.client',
                        'tag': 'show_dialog',
                        'params': {
                            'title': 'Records Deleted',
                            'message': msg + '\nSuccessfully locked in Vacation'
                        }
                    }
                record.action_compute_sheet()
                return {
                    'type': 'ir.actions.client',
                    'tag': 'show_dialog',
                    'params': {
                        'title': 'Success',
                        'message': 'Successfully locked in Vacation'
                    }
                }
            else:
                record.action_compute_sheet()
                return {
                    'type': 'ir.actions.client',
                    'tag': 'show_dialog',
                    'params': {
                        'title': 'Error',
                        'message': 'Already locked in Vacation'
                    }
                }


class hr_payslip_run_ext(models.Model):
    _inherit = 'hr.payslip.run'

    excel_file = fields.Binary(string="Excel File")

    def close_all_payslips(self):
        for rec in self:
            for slip in rec.slip_ids:
                if slip.state == 'draft':
                    slip.action_payslip_done()

    def import_excel_data(self):
        for record in self:
            # Load the Excel file
            file_content = openpyxl.load_workbook(filename=io.BytesIO(base64.b64decode(record.excel_file)))
            sheet = file_content.active

            type_mapping = {
                'LDADD': 'Amount',
                'PTADD': 'Amount',
                'BADD': 'Amount',
                'PTSDADD': 'Amount',
                'PTHOADD': 'Amount',
                'PTZHADD': 'Amount',
                'PTRDADD': 'Amount',
                'PTHIADD': 'Amount',
                'PTE5ADD': 'Amount',
                'PTWEADD': 'Amount',
                'PTM1ADD': 'Amount',
                'PTM2ADD': 'Amount',
                'PTM3ADD': 'Amount',
                'PTM4ADD': 'Amount',
                'PTM5ADD': 'Amount',
                'PTM7ADD': 'Amount',
                'PTM8ADD': 'Amount',
                'OIADD': 'Amount',
                'VCADD': 'Days',
                'OADD': 'Hours',
                'IOADD': 'Hours',
                'RMADD': 'Amount',
                'SALAR': 'Amount',
                'CVDED': 'Amount',
                'FDED': 'Amount',
                'PLDED': 'Amount',
                'LDDED': 'Days',
                'UVDED': 'Days',
                'DDED': 'Amount',
                'ODED': 'Amount',
                'TADED': 'Days',
                'EODED': 'Hours',
            }

            header_mapping = {
                'Loan Disbursement Add': 'LDADD',
                'Part Time Payment': 'PTADD',
                'Bonus Add': 'BADD',
                'Part Time Sadiq Payment': 'PTSDADD',
                'Part Time Head Office Payment': 'PTHOADD',
                'Part Time Zahra Payment': 'PTZHADD',
                'Part Time Redha Payment': 'PTRDADD',
                'Part Time Halliburton Payment': 'PTHIADD',
                'Part Time Express 05 Payment': 'PTE5ADD',
                'Part Time Warehouse Payment': 'PTWEADD',
                'Part Time M1 Payment': 'PTM1ADD',
                'Part Time M2 Payment': 'PTM2ADD',
                'Part Time M3 Payment': 'PTM3ADD',
                'Part Time M4 Payment': 'PTM4ADD',
                'Part Time M5 Payment': 'PTM5ADD',
                'Part Time M7 Payment': 'PTM7ADD',
                'Part Time M8 Payment': 'PTM8ADD',
                'Other Income Payment': 'OIADD',
                'Vacation Compensation (Days)': 'VCADD',
                'Overtime Add (Hours)': 'OADD',
                'Inventory Overtime (Hours)': 'IOADD',
                'Reimbursement': 'RMADD',
                'Salary Arrears': 'SALAR',
                'Cashier Variance': 'CVDED',
                'Fine': 'FDED',
                'Personal Loan': 'PLDED',
                'Leave Days (Days)': 'LDDED',
                'Unpaid Vacation (Days)': 'UVDED',
                'Disciplinary Deduction': 'DDED',
                'Other Deduction': 'ODED',
                'Total Absence (Days)': 'TADED',
                'Shift Lateness/ Early Out (Hours)': 'EODED',
            }

            row_count = 2
            for row in sheet.iter_rows(min_row=2, min_col=8):
                print(row_count)
                date_from = sheet.cell(row=row_count, column=3).value
                date_obj = xlrd.xldate_as_datetime(date_from, 0)
                date_from = date_obj.strftime("%Y-%m-%d")
                date_to = sheet.cell(row=row_count, column=4).value
                date_obj = xlrd.xldate_as_datetime(date_to, 0)
                date_to = date_obj.strftime("%Y-%m-%d")

                payslipLine = {
                    'contract_id': sheet.cell(row=row_count, column=1).value,
                    'slip_id': sheet.cell(row=row_count, column=2).value,
                    'date_from': date_from,
                    'date_to': date_to
                }
                column = 7
                for cell in row:
                    column += 1
                    print(column)
                    if cell.value is not None:
                        description = sheet.cell(row=1, column=column).value
                        code = header_mapping[description]
                        type = type_mapping[code]
                        amount = cell.value
                        payslipLine['rule_name'] = description
                        payslipLine['rule_code'] = code
                        payslipLine['rule_type'] = type
                        payslipLine['amount'] = amount
                        record.import_payslip_line(payslipLine)
                row_count += 1
                record.excel_file = None

    def import_payslip_line(self, payslipLine):
        description = payslipLine['rule_name']
        code = payslipLine['rule_code']
        type = payslipLine['rule_type'].lower()
        amount = payslipLine['amount']
        contract_id = payslipLine['contract_id']
        slip_id = payslipLine['slip_id']
        date_from = payslipLine['date_from']
        date_to = payslipLine['date_to']
        slip = self.env['hr.payslip'].search([
            ('id', '=', slip_id)
        ], limit=1)
        if type == 'days':
            existing_code = self.env['hr.payslip.worked.days'].search([
                ('payslip_id', '=', slip_id),  # The model you want the external ID for
                ('code', '=', code)  # The ID of the record
            ], limit=1)

            if existing_code:
                new_no_of_days = existing_code.number_of_days + amount
                existing_code.write({
                    'number_of_days': new_no_of_days
                })
            else:
                self.env['hr.payslip.worked.days'].create({
                    'code': code,
                    'name': description,
                    'number_of_days': amount,
                    'number_of_hours': 0,
                    'contract_id': contract_id,
                    'payslip_id': slip_id,
                    'sequence': 10,
                })
        elif type == 'hours':
            existing_code = self.env['hr.payslip.worked.days'].search([
                ('payslip_id', '=', slip_id),  # The model you want the external ID for
                ('code', '=', code)  # The ID of the record
            ], limit=1)

            if existing_code:
                new_number_of_hours = existing_code.number_of_hours + amount
                existing_code.write({
                    'number_of_hours': new_number_of_hours
                })
            else:
                self.env['hr.payslip.worked.days'].create({
                    'code': code,
                    'name': description,
                    'number_of_days': 0,
                    'number_of_hours': amount,
                    'contract_id': contract_id,
                    'payslip_id': slip_id,
                    'sequence': 10,
                })
        elif type == 'amount':
            existing_code = self.env['hr.payslip.input'].search([
                ('payslip_id', '=', slip_id),  # The model you want the external ID for
                ('code', '=', code)  # The ID of the record
            ], limit=1)

            if existing_code:
                new_amount = existing_code.amount + amount
                existing_code.write({
                    'amount': new_amount
                })
            else:
                self.env['hr.payslip.input'].create({
                    'code': code,
                    'name': description,
                    'amount': amount,
                    'date_to': date_to,
                    'date_from': date_from,
                    'contract_id': contract_id,
                    'payslip_id': slip_id,
                    'sequence': 10,
                })
        slip.action_compute_sheet()
        # self.recompute_all_sheet()

    def import_wizard(self):
        action = self.env['ir.actions.actions']._for_xml_id('employee_extinsion.action_hr_payslip_batch_import_wizard')
        action['context'] = {
            'default_records': self.id
        }
        return action

    # Get all Payslips then recompute them all
    def recompute_all_sheet(self):
        for record in self:
            for slip in record.slip_ids:
                slip.action_compute_sheet()
                # print(slip.employee_id.barcode)

    # Export Report about all payslips
    def export_batch_report(self):
        # Excel Header Creation
        headers = ['Badge ID', 'Employee Name', 'Hiring Date', 'Nationality', 'National ID', 'Work Location',
                   'Commercial Registration', 'Position',
                   'Department', 'Company', 'Basic Salary', 'Housing Allowance', 'Transportation Allowance',
                   'Food Allowance',
                   'Mobile Allowance', 'Other Allowance', 'Self Car Allowance', 'Part Time (Fixed)']
        expense_headers = ['Iqama Benefit Expense', 'Medical Ins. Benefit Expense', 'Air Ticket Benefit Expense']
        additions_rules = []
        deducations_rules = []
        all_pay_rules = self.env['hr.salary.rule'].search([])

        for rule in all_pay_rules:
            if rule.category_id.code == 'Additions':
                additions_rules.append(rule.name)
            if rule.category_id.code == 'DED':
                deducations_rules.append(rule.name)

        headers.append('Gross')
        headers.extend(additions_rules)
        headers.append('Total Additions')
        headers.extend(expense_headers)
        headers.append('Total Absence Days')
        deducations_rules.insert(2, "Saudi GOSI In Vacation")
        deducations_rules.insert(3, "Company GOSI")
        headers.extend(deducations_rules)
        headers.append('Total Deductions')

        headers.append('Net')
        headers.append('EOS')
        headers.append('Vac')
        headers.append('C2C')
        headers.append('Payment Method')
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet()
        batch_name = ""
        # headers
        format_bold = workbook.add_format({
            'bold': True
        })

        col = 0
        row = 1
        for head in headers:
            sheet.write(row, col, head, format_bold)
            col += 1
        row += 1

        # Get all values
        for record in self:
            batch_name = record.name
            for slip in record.slip_ids:
                # slip.action_compute_sheet()
                additions = {}
                dedections = {}
                total_add = 0
                total_ded = 0
                total_absence = 0
                saudi_gosi_vac = 0
                company_gosi = 0
                vacation_compenstion = 0
                loan_disbursment = 0
                personal_loan = 0
                leave_days = 0
                net = 0
                gross = 0
                c2c = 0

                basic_info = [slip.employee_id.barcode,
                              slip.employee_id.name,
                              slip.contract_id.date_start,
                              slip.employee_id.country_id.name,
                              slip.employee_id.identification_id,
                              slip.employee_id.company_id.name,
                              slip.contract_id.x_commercial_registration,
                              slip.employee_id.job_id.name,
                              slip.employee_id.department_id.name,
                              slip.contract_id.x_assigned_company,
                              slip.contract_id.wage,
                              slip.contract_id.x_Housing_Allowance,
                              slip.contract_id.x_Transport_Allowance,
                              slip.contract_id.x_Food_Allowance,
                              slip.contract_id.x_Mobile_Allowances,
                              slip.contract_id.other_allowance,
                              slip.contract_id.x_Self_Car_Allowance,
                              slip.contract_id.x_Part_Time]

                vac = slip.contract_id.x_Vaction_Cost
                eos = slip.contract_id.x_EOS
                air_ticket = slip.contract_id.x_Air_Ticket_Benefit
                medical = slip.contract_id.x_Medical_inc_Benefit
                iqama = slip.contract_id.x_Iqama_Benefit
                paymentMethod = slip.struct_id.payment_method
                for worked in slip.worked_days_line_ids:
                    if worked.code == 'TADED':
                        total_absence = worked.number_of_days

                for line in slip.line_ids:
                    if line.category_id.code == 'GROSS':
                        gross = line.amount
                    if line.category_id.code == 'NET':
                        net = line.amount
                    if line.category_id.code == 'Additions':
                        additions[line.display_name] = line.amount
                        total_add += line.amount
                    if line.category_id.code == 'DED':
                        dedections[line.display_name] = line.amount
                        total_ded += line.amount
                    if line.category_id.code == 'COMP':
                        company_gosi += line.amount
                    if line.code == 'GOSI_VAC':
                        saudi_gosi_vac += line.amount
                    if line.code == 'VCADD':
                        vacation_compenstion = line.amount
                    if line.code == 'LDADD':
                        loan_disbursment = line.amount
                    if line.code == 'PLDED':
                        personal_loan = line.amount
                    if line.code == 'LDDED':
                        leave_days = line.amount

                # data
                col = 0
                for info in basic_info:
                    sheet.write(row, col, info)
                    col += 1

                for add in additions:
                    index = headers.index(add)
                    sheet.write(row, index, additions[add])

                for ded in dedections:
                    index = headers.index(ded)
                    sheet.write(row, index, dedections[ded])

                extended_info = {"Iqama Benefit Expense": iqama,
                                 "Medical Ins. Benefit Expense": medical,
                                 "Air Ticket Benefit Expense": air_ticket,
                                 "Vac": vac,
                                 "EOS": eos,
                                 "Total Additions": total_add,
                                 "Total Deductions": total_ded,
                                 "Total Absence Days": total_absence,
                                 "Saudi GOSI In Vacation": saudi_gosi_vac,
                                 "Company GOSI": company_gosi,
                                 "Payment Method": paymentMethod.upper(),
                                 "Net": net,
                                 "Gross": gross
                                 }
                for ex in extended_info:
                    index = headers.index(ex)
                    sheet.write(row, index, extended_info[ex])
                # - Total Def + Personal Locan
                comp_exp = vac + eos + abs(company_gosi) + iqama + medical + air_ticket + saudi_gosi_vac
                # net does not work as we make it 0 in vacations
                c2c = comp_exp + (gross + total_add + total_ded) - (
                        loan_disbursment + vacation_compenstion) + personal_loan + leave_days
                index = headers.index('C2C')
                sheet.write(row, index, c2c)

                row += 1

        accounting_format = workbook.add_format(
            {'num_format': '_(* #,##0.00_);_(* (#,##0.00);_(* "-"??_);_(@_)'})
        for i in range(10, 65):
            subtotal_formula = f"=SUBTOTAL(9,{xl_col_to_name(i)}3:{xl_col_to_name(i)}{row})"
            sheet.write_formula(f"{xl_col_to_name(i)}1", subtotal_formula, accounting_format)

        sheet.freeze_panes(2, 2)
        date_format = workbook.add_format({'num_format': 'dd-mm-yyyy'})
        sheet.set_column(2, 2, 15, date_format)
        sheet.autofit()
        workbook.close()
        output.seek(0)

        # Convert the file to base64 to prepare it for download
        file_data = base64.b64encode(output.read())

        # Save the file in the model (or you can return it for immediate download)
        attachment = self.env['ir.attachment'].create({
            'name': 'Payslip Report - ' + batch_name + '.xlsx',
            'type': 'binary',
            'datas': file_data,
            'store_fname': 'payslip_report_' + batch_name + '.xlsx',
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            'res_model': 'hr.payslip.run',
            'res_id': self.id,
        })

        # Return the download URL or redirect to it
        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/%s?download=true' % attachment.id,
            'target': 'self',
        }

    # WPS Report
    def wps_report(self):
        headers = ['Bank', 'Account', 'Emp Name', 'Badge', 'national number', 'Net', 'Basic', 'Housing', 'All&Add',
                   'Ded', 'Remarks', 'Department']

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})

        market_sheet = workbook.add_worksheet('Market WPS')
        food_sheet = workbook.add_worksheet('Food WPS')
        net_0 = workbook.add_worksheet('Net 0')
        cash_sheet = workbook.add_worksheet('Cash')
        all_sheet = workbook.add_worksheet('All')
        batch_name = ""
        col = 0
        row = 0

        for head in headers:
            market_sheet.write(row, col, head)
            food_sheet.write(row, col, head)
            cash_sheet.write(row, col, head)
            net_0.write(row, col, head)
            all_sheet.write(row, col, head)
            col += 1

        row += 1
        row_market = 1
        row_food = 1
        row_cash = 1
        row_net_0 = 1
        row_all = 1
        for record in self:
            batch_name = record.name
            for slip in record.slip_ids:
                total_add = 0
                total_ded = 0
                net = 0
                remarks = record.name
                dep = slip.employee_id.contract_id.x_assigned_company
                if "Market" in dep:
                    dep = "MKT"
                if "Industry" in dep:
                    dep = "IND"
                if "Food" in dep:
                    dep = "FOOD"
                if "Water" in dep:
                    dep = "KHAIR"

                for line in slip.line_ids:
                    if line.category_id.code == 'NET':
                        net = line.amount
                    if line.category_id.code == 'Additions':
                        total_add += line.amount
                    if line.category_id.code == 'DED':
                        total_ded += line.amount

                total_add += (slip.contract_id.x_Transport_Allowance +
                              slip.contract_id.x_Food_Allowance +
                              slip.contract_id.x_Mobile_Allowances +
                              slip.contract_id.other_allowance +
                              slip.contract_id.x_Self_Car_Allowance +
                              slip.contract_id.x_Part_Time)

                net_check = slip.contract_id.wage + slip.contract_id.x_Housing_Allowance + total_add + total_ded
                if net == net_check:
                    print("ok")
                else:
                    def to_money(val):
                        return Decimal(str(val)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

                    total_add = to_money(total_add)
                    total_ded = to_money(total_ded)

                    diff = net - net_check
                    diff = to_money(diff)
                    if abs(diff) > Decimal('0.00'):
                        # Adjust one of the components
                        if total_add != Decimal('0.00'):
                            total_add += diff
                            total_add = total_add.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
                        else:
                            total_ded += diff
                            total_ded = total_ded.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
                    # if diff > 0:
                    #     net = net - diff
                    # else:
                    #     net = net + diff
                    # print(diff, "-", slip.employee_id.barcode)


                basic_info = [
                    slip.employee_id.bank_account_id.bank_name,
                    slip.employee_id.bank_account_id.acc_number,
                    slip.employee_id.name,
                    slip.employee_id.barcode,
                    slip.employee_id.identification_id,
                    net,
                    slip.contract_id.wage,
                    slip.contract_id.x_Housing_Allowance,
                    float(total_add),
                    float(abs(total_ded)),
                    remarks,
                    dep
                ]
                basic_cash_info = [
                    slip.employee_id.name,
                    slip.employee_id.barcode,
                    slip.employee_id.identification_id,
                    net,
                    slip.employee_id.contract_id.x_assigned_company
                ]
                # Sheet Assign
                structure = slip.struct_id.payment_method
                commercial_reg = slip.contract_id.x_commercial_registration

                col = 0
                inc_market = False
                inc_food = False
                inc_cash = False
                inc_net_0 = False
                for info in basic_info:
                    all_sheet.write(row_all, col, info)
                    if net == 0:
                        net_0.write(row_net_0, col, info)
                        inc_net_0 = True
                    elif structure == 'cash':
                        cash_sheet.write(row_cash, col, info)
                        inc_cash = True
                    else:
                        if commercial_reg == 'Market (2062008483)':
                            market_sheet.write(row_market, col, info)
                            inc_market = True
                        else:
                            food_sheet.write(row_food, col, info)
                            inc_food = True
                    col += 1
                row_all += 1
                if inc_cash:
                    row_cash += 1
                if inc_market:
                    row_market += 1
                if inc_food:
                    row_food += 1
                if inc_net_0:
                    row_net_0 += 1

        food_sheet.autofit()
        market_sheet.autofit()
        cash_sheet.autofit()
        net_0.autofit()
        all_sheet.autofit()

        workbook.close()
        output.seek(0)

        # Convert the file to base64 to prepare it for download
        file_data = base64.b64encode(output.read())

        # Save the file in the model (or you can return it for immediate download)
        attachment = self.env['ir.attachment'].create({
            'name': 'WPS Report - ' + batch_name + '.xlsx',
            'type': 'binary',
            'datas': file_data,
            'store_fname': 'wps_report.xlsx',
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            'res_model': 'hr.payslip.run',
            'res_id': self.id,
        })

        # Return the download URL or redirect to it
        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/%s?download=true' % attachment.id,
            'target': 'self',
        }

    def summary_report(self):

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})

        accounting_format = workbook.add_format(
            {'num_format': '_(* #,##0.00_);_(* (#,##0.00);_(* "-"??_);_(@_)'})
        merge_format = workbook.add_format({
            'bold': True, 'align': 'center', 'valign': 'vcenter',
            'bg_color': '#D9E1F2', 'border': 1
        })
        header_format = workbook.add_format({
            'bold': True, 'align': 'center', 'valign': 'vcenter',
            'border': 1
        })
        cell_format = workbook.add_format({'border': 1})
        bold = workbook.add_format({'bold': True})

        summary = workbook.add_worksheet('Summary')
        paydetail_c2c = workbook.add_worksheet('Payroll Detail (C2C)')
        staff_cost = workbook.add_worksheet('Staff Cost Budget.')
        sum_ho_cost = workbook.add_worksheet('Summary HO Cost')
        other_details = workbook.add_worksheet('Other Details')

        batch_name = self.name
        period = self.date_start
        self.write_summary_report(summary, period, self, accounting_format)
        self.write_c2c_report(paydetail_c2c, period, accounting_format)
        self.write_staff_cost_report(staff_cost, accounting_format, bold)
        insertRow = self.create_other_details_template(other_details, merge_format, header_format, cell_format)
        self.write_ho_cost_report(sum_ho_cost, accounting_format, bold)
        self.insert_other_details_rows(insertRow)

        # C2c

        summary.autofit()
        paydetail_c2c.autofit()
        staff_cost.autofit()
        other_details.autofit()
        workbook.close()
        output.seek(0)

        # Convert the file to base64 to prepare it for download
        file_data = base64.b64encode(output.read())

        # Save the file in the model (or you can return it for immediate download)
        attachment = self.env['ir.attachment'].create({
            'name': 'Accounting Report - ' + batch_name + '.xlsx',
            'type': 'binary',
            'datas': file_data,
            'store_fname': 'Accounting_report.xlsx',
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            'res_model': 'hr.payslip.run',
            'res_id': self.id,
        })

        # Return the download URL or redirect to it
        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/%s?download=true' % attachment.id,
            'target': 'self',
        }

    def write_summary_report(self, summary, period, records, accounting_format):
        """
        Generates a payroll summary report on the given worksheet.

        Args:
            summary: xlsxwriter worksheet object.
            headers: List of header titles to be written at the top of the sheet.
            records: Iterable of payroll batch records.
            accounting_format: xlsxwriter format object for accounting-styled cells.
        """
        row = 0
        col = 1
        headers = ['Description', 'Muntazah Markets Co', 'Muntazah Food Co', 'Muntazah Food Industry', 'Alkhair Water',
                   'Total SR']

        summary.write(row, 0, "Muntazah Group")
        row += 1
        summary.write(row, 0, "Payroll Summary")
        row += 1
        summary.write(row, 0, period.strftime("%B/%y"))
        row += 1
        # Write header row
        for head in headers:
            summary.write(row, col, head)
            col += 1

        # Entities of interest
        entities = ["Market", "Muntazah Food Co", "Muntazah Food Industry", "Water"]
        summary_keys = ["cash", "bank", "total"]

        # Initialize dictionaries for totals
        company_data = {e: {k: 0 for k in summary_keys} for e in entities}
        mkco_data = {e: 0 for e in entities}
        foco_data = {e: 0 for e in entities}

        # Extract and summarize data from records
        for record in records:
            for slip in record.slip_ids:
                dep = slip.employee_id.contract_id.x_assigned_company
                structure = slip.struct_id.payment_method
                commercial_reg = slip.contract_id.x_commercial_registration
                for line in slip.line_ids:
                    if line.category_id.code != 'NET':
                        continue
                    for ent in entities:
                        if ent in dep:
                            company_data[ent][structure] += line.amount
                            company_data[ent]["total"] += line.amount
                            if structure == 'bank':
                                if commercial_reg == 'Market (2062008483)':
                                    mkco_data[ent] += line.amount
                                else:
                                    foco_data[ent] += line.amount

        # Helper to write grouped rows

        def write_summary_row(r, label, key):
            summary.write(r, 1, label)
            for i, ent in enumerate(entities):
                summary.write(r, i + 2, company_data[ent][key], accounting_format)
            total = sum(company_data[ent][key] for ent in entities)
            summary.write(r, 6, total, accounting_format)
            return r + 1

        # Start writing rows

        row += 1
        row = write_summary_row(row, "Payroll-Net Salary", "total")
        summary.write(row, 1, "WPS")
        row += 1
        row = write_summary_row(row, "Bank", "bank")
        row = write_summary_row(row, "Cash", "cash")
        summary.write(row, 1, "Returned")

        # Write subtotal formulas
        row += 2
        summary.write(row, 1, "Total WPS")
        for i, col_letter in enumerate(["C", "D", "E", "F", "G"]):
            formula = f"=SUBTOTAL(9,{col_letter}{row - 3}:{col_letter}{row - 1})"
            summary.write_formula(f"{col_letter}{row + 1}", formula, accounting_format)

        # Funds Requirement: MKCO
        row += 2
        summary.write(row, 1, "Funds Requirement")
        row += 1
        summary.write(row, 1, "Muntazah Markets Co")
        for ent in entities:
            row += 1
            label = "Al-Khair Water" if ent == "Water" else ent
            summary.write(row, 2, label)
            summary.write(row, 6, mkco_data[ent], accounting_format)

        row += 1
        summary.write(row, 2, "Total Muntazah Markets Co")
        summary.write_formula(f"G{row + 1}", f"=SUBTOTAL(9,G{row - 3}:G{row})", accounting_format)

        # Funds Requirement: FOCO
        row += 2
        summary.write(row, 1, "Muntazah Food Co")
        for ent in entities:
            row += 1
            label = "Al-Khair Water" if ent == "Water" else ent
            summary.write(row, 2, label)
            summary.write(row, 6, foco_data[ent], accounting_format)

        row += 1
        summary.write(row, 2, "Total Muntazah Food Co")
        summary.write_formula(f"G{row + 1}", f"=SUBTOTAL(9,G{row - 3}:G{row})", accounting_format)

        return summary

    def write_c2c_report(self, sheet, period, accounting_format):
        c2c_headers = ['9001', '2001', '2002', '5551', '2003', '2004', '6001', '2005', '2007', '2008',
                       '5002', '3001', '3002', '3003', '3004', '3005', '', '10101-PROD', '10101-HO', '10101-HO', '']
        c2c_headers_des = ['Head Office', 'Muntazah 1', 'Muntazah 2', 'Kitchen', 'Muntazah 3', 'Muntazah 4',
                           'Muntazah 4-Online', 'Muntazah 5', 'Muntazah 7', 'Muntazah 8', 'CWH - Majdiya',
                           'Express 01 Sadiq', 'Express 02 Redha', 'Express 03 Zahra', 'Express 04 Halliburton',
                           'Express 05 Makkah St.', 'MFC', 'MFI-P', 'MFI', 'WTR', 'Total']
        c2c_companies = ['Head Office', 'Muntazah 1', 'Muntazah 2', 'Dep-Kitchen', 'Muntazah 3', 'Muntazah 4',
                         'Dep-E-commerce Operation', 'Muntazah 5', 'Muntazah 7', 'Muntazah 8', 'CWH',
                         'Express 01 Sadiq', 'Express 02 Redha', 'Express 03 Zahra', 'Express 04 Halliburton',
                         'Express 05 Makkah St.', 'C-MFC', 'Dep-Production', 'Muntazah Food Industry', 'Alkhair Water']

        row = 0
        sheet.write(row, 0, "Muntazah Group")
        row += 1
        sheet.write(row, 0, "Payroll Summary")
        row += 1
        sheet.write(row, 0, period.strftime("%B/%y"))
        row += 1
        col = 2
        for title in c2c_headers:
            sheet.write(row, col, title)
            col += 1
        row += 1
        col = 2
        for title in c2c_headers_des:
            sheet.write(row, col, title)
            col += 1
        row += 1
        # ------------------------------------------------Income-----------------------------------------------
        sheet.write(row, 0, "Incomes")
        rule_code_inc = ['BASIC', 'HA', 'Transport', 'Food', 'Mobile', 'Other', 'SelfCar', 'FixedPT', 'BADD', 'LDADD',
                         'PTADD', 'VCADD', 'OADD', 'PTHOADD', 'PTSDADD', 'PTZHADD', 'PTRDADD', 'PTHIADD', 'PTE5ADD',
                         'PTWEADD', 'PTM1ADD', 'PTM2ADD', 'PTM3ADD', 'PTM4ADD', 'PTM5ADD', 'PTM7ADD', 'PTM8ADD',
                         'SALAR', 'IOADD', 'RMADD', 'OIADD']
        row, seq = self.get_payslip_line_per_company(rule_code_inc, c2c_companies, sheet, row, 0)
        row += 1
        sheet.write(row, 1, "Total Income")
        for i in range((row - len(rule_code_inc)) - 1, row - 1):
            subtotal_formula = f"=sum({xl_col_to_name(2)}{i + 2}:{xl_col_to_name(len(c2c_companies) + 1)}{i + 2})"
            sheet.write_formula(i + 1, 22, subtotal_formula, accounting_format)

        for i in range(3, 24):
            subtotal_formula = f"=sum({xl_col_to_name(i - 1)}{row - len(rule_code_inc) + 1}:{xl_col_to_name(i - 1)}{row})"
            sheet.write_formula(row, i - 1, subtotal_formula, accounting_format)

        # ------------------------------------------------Deductions-----------------------------------------------

        row += 2
        sheet.write(row, 0, "Deductions")
        rule_code_Ded = ['GOSI', 'CVDED', 'FDED', 'PLDED', 'LDDED', 'UVDED', 'DDED', 'ODED', 'TADED', 'EODED', 'HSD']
        row, seq = self.get_payslip_line_per_company(rule_code_Ded, c2c_companies, sheet, row, seq)
        row += 1
        sheet.write(row, 1, "Total Deductions")
        for i in range((row - len(rule_code_Ded)) - 1, row - 1):
            subtotal_formula = f"=sum({xl_col_to_name(2)}{i + 2}:{xl_col_to_name(len(c2c_companies) + 1)}{i + 2})"
            sheet.write_formula(i + 1, 22, subtotal_formula, accounting_format)

        for i in range(3, 24):
            subtotal_formula = f"=SUM({xl_col_to_name(i - 1)}{row - len(rule_code_Ded) + 1}:{xl_col_to_name(i - 1)}{row})"
            sheet.write_formula(row, i - 1, subtotal_formula, accounting_format)

        # --------------------------------------------------Net-----------------------------------------------

        row += 2
        sheet.write(row, 1, "Total Net")
        for i in range(3, 23):
            subtotal_formula = f"={xl_col_to_name(i - 1)}{row - len(rule_code_Ded) - 4}+{xl_col_to_name(i - 1)}{row - 1}"
            sheet.write_formula(row, i - 1, subtotal_formula, accounting_format)

        subtotal_formula = f"=sum(C{row + 1}:V{row + 1})"
        sheet.write_formula(row, 22, subtotal_formula, accounting_format)

        # --------------------------------------------------EXPENSES-----------------------------------------------
        row += 1
        sheet.write(row, 0, "Expense")
        rule_code = ['GOSI_COMP', 'GOSI_COMP_Hazards', 'GCNS']
        row, seq = self.get_payslip_line_per_company_GOSI_COMP(rule_code, c2c_companies, sheet, row, seq)
        rule_code = ['GOSI_VAC', 'IqamaExp', 'MedicalExp', 'AirTicketExp', 'VactionExp', 'EosExp']
        row, seq = self.get_payslip_line_per_company_Expense(rule_code, c2c_companies, sheet, row, seq)

        row += 1
        sheet.write(row, 1, "Total Expenses")
        # +1 in for To include GOSI Comapny
        for i in range((row - len(rule_code)) - 2, row - 1):
            subtotal_formula = f"=sum({xl_col_to_name(2)}{i + 2}:{xl_col_to_name(len(c2c_companies) + 1)}{i + 2})"
            sheet.write_formula(i + 1, 22, subtotal_formula, accounting_format)

        for i in range(3, 24):
            subtotal_formula = f"=SUM({xl_col_to_name(i - 1)}{row - len(rule_code)}:{xl_col_to_name(i - 1)}{row})"
            sheet.write_formula(row, i - 1, subtotal_formula, accounting_format)

        # --------------------------------------------------C2C-----------------------------------------------

        row += 2
        sheet.write(row, 1, "C2C")
        for i in range(3, 23):
            # Exp63 + Net55 - (loan_dis16 + vac_com18) + Personal_Loan45 + leave_days46
            subtotal_formula = f"={xl_col_to_name(i - 1)}63+{xl_col_to_name(i - 1)}54-({xl_col_to_name(i - 1)}16+{xl_col_to_name(i - 1)}18)+{xl_col_to_name(i - 1)}44+{xl_col_to_name(i - 1)}45"
            sheet.write_formula(row, i - 1, subtotal_formula, accounting_format)

        subtotal_formula = f"=sum(C{row + 1}:V{row + 1})"
        sheet.write_formula(row, 22, subtotal_formula, accounting_format)

    def write_staff_cost_report(self, sheet, accounting_format, bold):
        rules = ['IqamaExp', 'MedicalExp', 'AirTicketExp', 'VactionExp', 'EosExp', 'GOSI_COMP', 'GOSI_COMP_Hazards',
                 'GCNS', 'GOSI_VAC',
                 'PLDED', 'LDDED']
        rules2 = ['VCADD', 'LDADD']

        ruleNetCategory = ['BASIC', 'ALW', 'DED', 'Additions']

        totalNet = self.env['hr.payslip.line'].search([
            ('category_id.code', 'in', ruleNetCategory),
            ('slip_id.payslip_run_id', '=', self.id),
        ])

        total = self.env['hr.payslip.line'].search([
            ('code', 'in', rules),
            ('slip_id.payslip_run_id', '=', self.id),
        ])

        total2 = self.env['hr.payslip.line'].search([
            ('code', 'in', rules2),
            ('slip_id.payslip_run_id', '=', self.id),
        ])

        # Get totals for each set
        totals_net, employees_a = self.aggregate_payslip_lines(totalNet)
        totals_a, _ = self.aggregate_payslip_lines(total)
        totals_b, _ = self.aggregate_payslip_lines(total2)

        # Build result with subtraction: A - B
        report_data = []

        # Use union of keys from both sets to avoid missing pairs
        all_keys = set(totals_a.keys()) | set(totals_b.keys()) | set(totals_net.keys())

        for key in all_keys:
            company, department, assigned_company = key
            total_net = totals_net.get(key, 0.0)
            total_a = totals_a.get(key, 0.0)
            total_b = totals_b.get(key, 0.0)
            diff = (total_net + total_a) - total_b
            employee_count = len(employees_a.get(key, set()))

            report_data.append({
                'company_name': company.name if company else 'No Company',
                'department_name': department.name if department else 'No Department',
                'assigned_company': assigned_company,
                'difference': diff,
                'employee_count': employee_count
            })

        for row in report_data:
            if row['assigned_company'] == 'Muntazah Food Co':
                report_data.append({
                    'company_name': 'MFC',
                    'department_name': row['department_name'],
                    'assigned_company': '',
                    'difference': row['difference'],
                    'employee_count': row['employee_count']
                })
                row['difference'] = 0
                row['employee_count'] = 0
                print('MFC-', row['company_name'])
        kitTotal = 0
        kitEmp = 0
        comTotal = 0
        comEmp = 0
        for row in report_data:
            if row['department_name'] == 'Kitchen':
                kitTotal += row['difference']
                kitEmp += row['employee_count']
                row['difference'] = 0
                row['employee_count'] = 0
                print('Kit-', row['company_name'])
            if row['department_name'] == 'E-commerce Operation':
                comTotal += row['difference']
                comEmp += row['employee_count']
                row['difference'] = 0
                row['employee_count'] = 0
                print('ECom-', row['company_name'])
        report_data.append({
            'company_name': 'E-commerce Operation',
            'department_name': 'E-commerce Operation',
            'assigned_company': '',
            'difference': comTotal,
            'employee_count': comEmp
        })
        report_data.append({
            'company_name': 'Kitchen',
            'department_name': 'Kitchen',
            'assigned_company': '',
            'difference': kitTotal,
            'employee_count': kitEmp
        })

        target_prefix = 'Express'
        aggregated = defaultdict(lambda: {'difference': 0.0, 'employee_count': 0})
        for row in report_data:
            company = row['company_name']
            department = row['department_name']
            diff = row['difference']

            # Merge companies that start with target prefix
            if company.startswith(target_prefix):
                merged_company = target_prefix
                print('Exp-', row['company_name'])
            else:
                if diff != 0:
                    merged_company = company  # Leave others untouched
                else:
                    merged_company = None

            if merged_company:
                key = (merged_company, department)

                # Aggregate totals
                aggregated[key]['difference'] += row['difference']
                aggregated[key]['employee_count'] += row['employee_count']

        merged_report_data = []
        for (company, department), values in aggregated.items():
            merged_report_data.append({
                'company_name': company,
                'department_name': department,
                'difference': values['difference'],
                'employee_count': values['employee_count']
            })

        # Extract unique departments and companies
        departments = sorted({row['department_name'] for row in merged_report_data})
        companies = sorted({row['company_name'] for row in merged_report_data})
        companies = ['Head Office', 'Muntazah 1', 'Muntazah 2', 'Kitchen', 'Muntazah 3', 'Muntazah 4',
                     'E-commerce Operation', 'Muntazah 5', 'Muntazah 7', 'Muntazah 8', 'CWH', 'Express',
                     'MFC', 'Muntazah Food Industry', 'Alkhair Water']
        # Build matrices
        difference_matrix = defaultdict(lambda: defaultdict(float))
        employee_matrix = defaultdict(lambda: defaultdict(int))

        for row in merged_report_data:
            dept = row['department_name']
            comp = row['company_name']
            difference_matrix[dept][comp] += row['difference']
            employee_matrix[dept][comp] += row['employee_count']

        # Start row for each table
        diff_start_row = 0
        emp_start_row = len(departments) + 4  # Leave gap between tables
        sheet.write(diff_start_row, 0, "C2C", bold)
        sheet.write(diff_start_row + 1, 0, "Department / Company", bold)

        for col, company in enumerate(companies):
            sheet.write(diff_start_row + 1, col + 1, company, bold)
        sheet.write(diff_start_row + 1, len(companies) + 1, "Total", bold)

        for row, dept in enumerate(departments):
            diff_row_sum = 0
            sheet.write(diff_start_row + 2 + row, 0, dept, bold)
            for col, company in enumerate(companies):
                value = difference_matrix[dept][company]
                sheet.write(diff_start_row + 2 + row, col + 1, value, accounting_format)
                diff_row_sum += value
            sheet.write(diff_start_row + 2 + row, len(companies) + 1, diff_row_sum, accounting_format)

        # Column totals for difference
        sheet.write(diff_start_row + 2 + len(departments), 0, "Total", bold)
        for col, company in enumerate(companies):
            col_sum = sum(difference_matrix[dept][company] for dept in departments)
            sheet.write(diff_start_row + 2 + len(departments), col + 1, col_sum, accounting_format)
        grand_total = sum(sum(difference_matrix[d].values()) for d in departments)
        sheet.write(diff_start_row + 2 + len(departments), len(companies) + 1, grand_total, accounting_format)

        sheet.write(emp_start_row, 0, "Employee Count", bold)
        sheet.write(emp_start_row + 1, 0, "Department / Company", bold)

        for col, company in enumerate(companies):
            sheet.write(emp_start_row + 1, col + 1, company, bold)
        sheet.write(emp_start_row + 1, len(companies) + 1, "Total", bold)

        for row, dept in enumerate(departments):
            emp_row_sum = 0
            sheet.write(emp_start_row + 2 + row, 0, dept, bold)
            for col, company in enumerate(companies):
                value = employee_matrix[dept][company]
                sheet.write(emp_start_row + 2 + row, col + 1, value)
                emp_row_sum += value
            sheet.write(emp_start_row + 2 + row, len(companies) + 1, emp_row_sum)

        # Column totals for employee count
        sheet.write(emp_start_row + 2 + len(departments), 0, "Total", bold)
        for col, company in enumerate(companies):
            col_sum = sum(employee_matrix[dept][company] for dept in departments)
            sheet.write(emp_start_row + 2 + len(departments), col + 1, col_sum)
        grand_emp_total = sum(sum(employee_matrix[d].values()) for d in departments)
        sheet.write(emp_start_row + 2 + len(departments), len(companies) + 1, grand_emp_total)

    def write_ho_cost_report(self, sheet, accounting_format, bold):
        for rec in self:
            code_list = list(set(self.env['hr.contract'].search([]).mapped('x_assigned_company')))
            result = {}
            for code in code_list:
                contract = self.env['hr.contract'].search(['&',
                                                           ('x_assigned_company', '=', code),
                                                           '|', '|', '|', '|',
                                                           ('cost_alloc_market', '>', 0),
                                                           ('cost_alloc_mfi', '>', 0),
                                                           ('cost_alloc_water', '>', 0),
                                                           ('cost_alloc_mfc', '>', 0),
                                                           ('cost_alloc_holding', '>', 0),
                                                           ])
                payslips = self.env['hr.payslip'].search([('contract_id', 'in', contract.ids),
                                                          ('payslip_run_id', '=', rec.id)])
                dept_data = {}
                for payslip in payslips:
                    department = payslip.employee_id.department_id.name or 'No Department'

                    if department not in dept_data:
                        dept_data[department] = {
                            'staff_ids': set(),
                            'custom_totals': {
                                'alloc_market': 0.0,
                                'alloc_mfi': 0.0,
                                'alloc_water': 0.0,
                                'alloc_mfc': 0.0,
                                'alloc_holding': 0.0,
                            }
                        }
                    in_vac = payslip.line_ids.filtered(lambda l: l.code == 'VAC')
                    if not in_vac:
                        # Track staff
                        dept_data[department]['staff_ids'].add(payslip.employee_id.id)
                        total_add = 0
                        total_ded = 0
                        vacation_compenstion = 0
                        loan_disbursment = 0
                        personal_loan = 0
                        leave_days = 0
                        exp = 0
                        gross = 0
                        company_gosi = 0
                        c2c = 0
                        # get c2c and skip vac
                        for line in payslip.line_ids:
                            # Exp63 + Net55 - (loan_dis16 + vac_com18) + Personal_Loan45 + leave_days46
                            if line.category_id.code == 'GROSS':
                                gross = line.amount
                            if line.category_id.code == 'EXP':
                                exp += line.amount
                            if line.category_id.code == 'Additions':
                                total_add += line.amount
                            if line.category_id.code == 'DED':
                                total_ded += line.amount
                            if line.code == 'VCADD':
                                vacation_compenstion = line.amount
                            if line.code == 'LDADD':
                                loan_disbursment = line.amount
                            if line.code == 'PLDED':
                                personal_loan = line.amount
                            if line.code == 'LDDED':
                                leave_days = line.amount
                            if line.category_id.code == 'COMP':
                                company_gosi += line.amount

                        c2c = (exp + company_gosi) + (gross + total_add + total_ded) - (
                                loan_disbursment + vacation_compenstion) + personal_loan + leave_days

                        contract = payslip.contract_id
                        print(contract.name + '-' + str(c2c))
                        market_perc = 0 if contract.cost_alloc_market == 0 else contract.cost_alloc_market / 100
                        mfi_perc = 0 if contract.cost_alloc_mfi == 0 else contract.cost_alloc_mfi / 100
                        water_perc = 0 if contract.cost_alloc_water == 0 else contract.cost_alloc_water / 100
                        mfc_perc = 0 if contract.cost_alloc_mfc == 0 else contract.cost_alloc_mfc / 100
                        holding_perc = 0 if contract.cost_alloc_holding == 0 else contract.cost_alloc_holding / 100
                        print(str(market_perc) + '-' + str(mfi_perc) + '-' + str(water_perc) + '-' + str(
                            mfc_perc) + '-' + str(holding_perc))
                        # Accumulate
                        dept_data[department]['custom_totals']['alloc_market'] += c2c * market_perc
                        dept_data[department]['custom_totals']['alloc_mfi'] += c2c * mfi_perc
                        dept_data[department]['custom_totals']['alloc_water'] += c2c * water_perc
                        dept_data[department]['custom_totals']['alloc_mfc'] += c2c * mfc_perc
                        dept_data[department]['custom_totals']['alloc_holding'] += c2c * holding_perc

                result[code] = {
                    dept: {
                        'staff_count': len(data['staff_ids']),
                        'totals': data['custom_totals']
                    } for dept, data in dept_data.items()
                }

        self.ho_cost_to_sheet(sheet, result, accounting_format, bold)
        print()

    def ho_cost_to_sheet(self, sheet, grouped_data, number_format, bold, start_row=0):

        table_headers = ['Department', 'Number of Staff', 'Market', 'MFI', 'Water', 'MFC', 'HLD', 'Row Total']
        custom_keys = ['alloc_market', 'alloc_mfi', 'alloc_water', 'alloc_mfc', 'alloc_holding']

        row = start_row

        for code_type, dept_data in grouped_data.items():
            # First, calculate group totals without writing yet
            total_staff = 0
            total_by_key = {key: 0.0 for key in custom_keys}

            for values in dept_data.values():
                total_staff += values['staff_count']
                for key in custom_keys:
                    total_by_key[key] += values['totals'].get(key, 0.0)

            # Skip group if no totals and no staff
            if total_staff == 0 and all(v == 0.0 for v in total_by_key.values()):
                continue  # Skip this group

            # Title row for group
            sheet.write(row, 0, f'Group: {code_type}', bold)
            row += 1

            # Table headers
            for col, header in enumerate(table_headers):
                sheet.write(row, col, header, bold)
            row += 1

            group_start_row = row  # remember where the table starts (for formulas)

            # Initialize column totals
            total_staff = 0
            total_by_key = {key: 0.0 for key in custom_keys}

            for dept, values in dept_data.items():
                staff_count = values['staff_count']
                custom_totals = values['totals']

                sheet.write(row, 0, dept)  # Department name
                sheet.write(row, 1, staff_count)  # Staff count
                total_staff += staff_count

                row_total = 0.0
                for i, key in enumerate(custom_keys):
                    amount = custom_totals.get(key, 0.0)
                    sheet.write(row, 2 + i, amount, number_format)
                    row_total += amount
                    total_by_key[key] += amount

                sheet.write(row, 2 + len(custom_keys), row_total, number_format)  # Row total
                row += 1

            # Totals row
            sheet.write(row, 0, 'Total', bold)
            sheet.write(row, 1, total_staff, bold)

            col_total = 0.0
            for i, key in enumerate(custom_keys):
                col_amount = total_by_key[key]
                sheet.write(row, 2 + i, col_amount, number_format)
                col_total += col_amount

            sheet.write(row, 2 + len(custom_keys), col_total, number_format)

            row += 2  # space before next group

    # Helper function to aggregate totals and employees
    def aggregate_payslip_lines(self, payslip_lines):
        totals = defaultdict(float)
        employees = defaultdict(set)

        for line in payslip_lines:
            company = line.slip_id.employee_id.company_id
            employee = line.slip_id.employee_id
            assigned_company = employee.contract_id.x_assigned_company
            department = employee.department_id
            key = (company, department, assigned_company)

            totals[key] += line.total
            if department and employee:
                employees[key].add(employee.id)

        return totals, employees

    def create_other_details_template(self, sheet, merge_format, header_format, cell_format):
        """
        Creates a structured layout on the given worksheet for 8 financial categories and
        provides a function to insert data rows dynamically.

        Args:
            sheet: A worksheet object from an xlsxwriter Workbook.

        Returns:
            A tuple of:
                - sheet: The same worksheet with the layout applied
                - insert_row_func: Function to insert rows into the right category
        """

        # Configuration
        categories = [
            "Other Income", "Vacation Compensation", "Other Deduction", "Personal Loan",
            "Loan Disbursement", "Reimbursement", "Salary Arrears", "Leave Days"
        ]
        sub_headers = ["S.No", "Employee ID", "Branch", "Description", "Amount"]
        section_width = 5
        section_gap = 1
        placeholder_rows = 22

        category_positions = {}
        row_tracker = {}

        for idx, cat in enumerate(categories):
            if idx < 4:
                start_row = 2
                header_row = 3
                base_data_row = 4
                start_col = 1 + idx * (section_width + section_gap)
            else:
                start_row = 28
                header_row = 29
                base_data_row = 30
                start_col = 1 + (idx - 4) * (section_width + section_gap)

            # Merge and write category title
            sheet.merge_range(start_row, start_col, start_row, start_col + section_width - 1, cat, merge_format)

            # Write sub-headers
            for i, header in enumerate(sub_headers):
                sheet.write(header_row, start_col + i, header, header_format)

            # Pre-fill S.No and placeholders
            for r in range(placeholder_rows):
                for c in range(section_width):
                    value = r + 1 if c == 0 else ""
                    sheet.write(base_data_row + r, start_col + c, value, cell_format)

            # Track base position
            category_positions[cat] = (base_data_row, start_col)
            row_tracker[cat] = base_data_row

        sheet.set_column('B:AZ', 18)

        # Define insertion function (skips S.No)
        def insert_row(category, data):
            row = row_tracker[category]
            start_row, start_col = category_positions[category]
            current_index = row - start_row

            # Write S.No if it's a new row beyond placeholder
            if current_index >= placeholder_rows:
                sheet.write(row, start_col, current_index + 1, cell_format)
                for c in range(1, section_width):
                    sheet.write(row, start_col + c, "", cell_format)

            for i, value in enumerate(data):
                # Offset by 1 to skip "S.No" column
                sheet.write(row, start_col + i + 1, value, cell_format)
            row_tracker[category] += 1

        return insert_row

    def insert_other_details_rows(self, insertRow):

        arr = ['OIADD', 'VCADD', 'ODED', 'PLDED', 'LDADD', 'RMADD', 'SALAR', 'LDDED']
        cat = ['Other Income', 'Vacation Compensation', 'Other Deduction', 'Personal Loan',
               'Loan Disbursement', 'Reimbursement', 'Salary Arrears', 'Leave Days']
        code_category_map = dict(zip(arr, cat))

        # Use in a for loop
        for code, category in code_category_map.items():
            code_lines = self.env['hr.payslip.line'].search([
                ('code', '=', code),
                ('slip_id.payslip_run_id', '=', self.id),
            ])

            for i, line in enumerate(code_lines):
                code_name = self.env['hr.salary.rule'].search([
                    ('code', '=', code)
                ])

                remark = ''
                remarks = self.env['hr.payslip.line.remarks'].search([
                    ('rule_name', '=', code_name.name),
                    ('payslip_id', '=', line.slip_id.id),
                ])

                if remarks:
                    remark = remarks.remarks

                insertRow(category,
                          [line.employee_id.barcode, line.employee_id.company_id.name, remark, line.amount])

    def get_payslip_line_per_company(self, rule_array, companies, sheet, row, seq):
        for idRule, rule in enumerate(rule_array):
            salary_rule = self.env['hr.salary.rule'].search([
                ('code', '=', rule)
            ], limit=1)
            row += 1
            seq += 1

            sheet.write(row, 0, seq)
            sheet.write(row, 1, salary_rule.name)
            company_totals = {}
            for idx, x in enumerate(companies):
                if x:
                    if x.startswith('C-'):
                        payslip_line = self.env['hr.payslip.line'].search([
                            ('slip_id.contract_id.x_assigned_company', '=', 'Muntazah Food Co'),
                            ('code', '=', rule),
                            ('slip_id.payslip_run_id', '=', self.id),
                        ])
                        total_sum = sum(payslip_line.mapped('total'))
                        sheet.write(row, 2 + idx, total_sum)

                        for line in payslip_line:
                            company = line.slip_id.employee_id.company_id
                            if company:
                                company_totals.setdefault(company.id, {
                                    'company_name': company.name,
                                    'total': 0.0
                                })
                                company_totals[company.id]['total'] += line.total
                    if x.startswith('Dep'):
                        payslip_line = self.env['hr.payslip.line'].search([
                            ('slip_id.employee_id.department_id.name', '=', x[4:]),
                            ('code', '=', rule),
                            ('slip_id.payslip_run_id', '=', self.id),
                        ])
                        total_sum = sum(payslip_line.mapped('total'))
                        sheet.write(row, 2 + idx, total_sum)

                        for line in payslip_line:
                            company = line.slip_id.employee_id.company_id
                            if company:
                                company_totals.setdefault(company.id, {
                                    'company_name': company.name,
                                    'total': 0.0
                                })
                                company_totals[company.id]['total'] += line.total
            for idx, x in enumerate(companies):
                if x:
                    if not x.startswith('Dep') and not x.startswith('C-'):
                        found = None
                        for data in company_totals.values():
                            if data['company_name'] == x:
                                found = data
                                break

                        payslip_line = self.env['hr.payslip.line'].search([
                            ('slip_id.employee_id.company_id.name', '=', x),
                            ('code', '=', rule),
                            ('slip_id.payslip_run_id', '=', self.id),

                        ])
                        total_sum = sum(payslip_line.mapped('total'))
                        if found:
                            total_sum = total_sum - found['total']
                        sheet.write(row, 2 + idx, total_sum)
        return row, seq

    def get_payslip_line_per_company_GOSI_COMP(self, rule_array, companies, sheet, row, seq):
        row += 1
        seq += 1

        sheet.write(row, 0, seq)
        sheet.write(row, 1, 'GOSI Company')
        company_totals = {}
        for idx, x in enumerate(companies):
            if x:
                if x.startswith('C-'):
                    payslip_line = self.env['hr.payslip.line'].search([
                        ('slip_id.contract_id.x_assigned_company', '=', 'Muntazah Food Co'),
                        ('code', 'in', rule_array),
                        ('slip_id.payslip_run_id', '=', self.id),
                    ])
                    total_sum = sum(payslip_line.mapped('total'))
                    sheet.write(row, 2 + idx, total_sum)

                    for line in payslip_line:
                        company = line.slip_id.employee_id.company_id
                        if company:
                            company_totals.setdefault(company.id, {
                                'company_name': company.name,
                                'total': 0.0
                            })
                            company_totals[company.id]['total'] += line.total
                if x.startswith('Dep'):
                    payslip_line = self.env['hr.payslip.line'].search([
                        ('slip_id.employee_id.department_id.name', '=', x[4:]),
                        ('code', 'in', rule_array),
                        ('slip_id.payslip_run_id', '=', self.id),
                    ])
                    total_sum = sum(payslip_line.mapped('total'))
                    sheet.write(row, 2 + idx, total_sum)

                    for line in payslip_line:
                        company = line.slip_id.employee_id.company_id
                        if company:
                            company_totals.setdefault(company.id, {
                                'company_name': company.name,
                                'total': 0.0
                            })
                            company_totals[company.id]['total'] += line.total
        for idx, x in enumerate(companies):
            if x:
                if not x.startswith('Dep') and not x.startswith('C-'):
                    found = None
                    for data in company_totals.values():
                        if data['company_name'] == x:
                            found = data
                            break

                    payslip_line = self.env['hr.payslip.line'].search([
                        ('slip_id.employee_id.company_id.name', '=', x),
                        ('code', 'in', rule_array),
                        ('slip_id.payslip_run_id', '=', self.id),

                    ])
                    total_sum = sum(payslip_line.mapped('total'))
                    if found:
                        total_sum = total_sum - found['total']
                    sheet.write(row, 2 + idx, total_sum)
        return row, seq

    def get_payslip_line_per_company_Expense(self, rule_array, companies, sheet, row, seq):
        for idRule, rule in enumerate(rule_array):
            salary_rule = self.env['hr.salary.rule'].search([
                ('code', '=', rule)
            ], limit=1)
            row += 1
            seq += 1

            sheet.write(row, 0, seq)
            sheet.write(row, 1, salary_rule.name)
            company_totals = {}
            for idx, x in enumerate(companies):
                if x:
                    if x.startswith('C-'):
                        payslip_line = self.env['hr.payslip.line'].search([
                            ('slip_id.contract_id.x_assigned_company', '=', 'Muntazah Food Co'),
                            ('code', '=', rule),
                            ('slip_id.payslip_run_id', '=', self.id),
                        ])
                        total_sum = sum(payslip_line.mapped('total'))
                        sheet.write(row, 2 + idx, total_sum)

                        for line in payslip_line:
                            company = line.slip_id.employee_id.company_id
                            if company:
                                company_totals.setdefault(company.id, {
                                    'company_name': company.name,
                                    'total': 0.0
                                })
                                company_totals[company.id]['total'] += line.total
                    if x.startswith('Dep'):
                        payslip_line = self.env['hr.payslip.line'].search([
                            ('slip_id.employee_id.department_id.name', '=', x[4:]),
                            ('code', '=', rule),
                            ('slip_id.payslip_run_id', '=', self.id),
                        ])
                        total_sum = sum(payslip_line.mapped('total'))
                        sheet.write(row, 2 + idx, total_sum)

                        for line in payslip_line:
                            company = line.slip_id.employee_id.company_id
                            if company:
                                company_totals.setdefault(company.id, {
                                    'company_name': company.name,
                                    'total': 0.0
                                })
                                company_totals[company.id]['total'] += line.total
            for idx, x in enumerate(companies):
                if x:
                    if not x.startswith('Dep') and not x.startswith('C-'):
                        found = None
                        for data in company_totals.values():
                            if data['company_name'] == x:
                                found = data
                                break

                        payslip_line = self.env['hr.payslip.line'].search([
                            ('slip_id.employee_id.company_id.name', '=', x),
                            ('code', '=', rule),
                            ('slip_id.payslip_run_id', '=', self.id),

                        ])
                        total_sum = sum(payslip_line.mapped('total'))
                        if found:
                            total_sum = total_sum - found['total']
                        sheet.write(row, 2 + idx, total_sum)
        return row, seq

    def export_adjustments(self):
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})

        workbook.add_vba_project(get_module_resource('employee_extinsion', 'static/src/bin/vbaProject.bin'))

        adj_sheet = workbook.add_worksheet('Adjustments')
        data_sheet = workbook.add_worksheet('Data')
        payslips_sheet = workbook.add_worksheet('Payslips')

        data = [
            ['LDADD', 'Loan Disbursement Add', 'Amount'],
            ['PTADD', 'Part Time Payment', 'Amount'],
            ['BADD', 'Bonus Add', 'Amount'],
            ['PTSDADD', 'Part Time Sadiq Payment', 'Amount'],
            ['PTHOADD', 'Part Time Head Office Payment', 'Amount'],
            ['PTZHADD', 'Part Time Zahra Payment', 'Amount'],
            ['PTRDADD', 'Part Time Redha Payment', 'Amount'],
            ['PTHIADD', 'Part Time Halliburton Payment', 'Amount'],
            ['PTE5ADD', 'Part Time Express 05 Payment', 'Amount'],
            ['PTWEADD', 'Part Time Warehouse Payment', 'Amount'],
            ['PTM1ADD', 'Part Time M1 Payment', 'Amount'],
            ['PTM2ADD', 'Part Time M2 Payment', 'Amount'],
            ['PTM3ADD', 'Part Time M3 Payment', 'Amount'],
            ['PTM4ADD', 'Part Time M4 Payment', 'Amount'],
            ['PTM5ADD', 'Part Time M5 Payment', 'Amount'],
            ['PTM7ADD', 'Part Time M7 Payment', 'Amount'],
            ['PTM8ADD', 'Part Time M8 Payment', 'Amount'],
            ['OIADD', 'Other Income Payment', 'Amount'],
            ['VCADD', 'Vacation Compensation (Days)', 'Days'],
            ['OADD', 'Overtime Add (Hours)', 'Hours'],
            ['IOADD', 'Inventory Overtime (Hours)', 'Hours'],
            ['RMADD', 'Reimbursement', 'Amount'],
            ['SALAR', 'Salary Arrears', 'Amount'],
            ['CVDED', 'Cashier Variance', 'Amount'],
            ['FDED', 'Fine', 'Amount'],
            ['PLDED', 'Personal Loan', 'Amount'],
            ['LDDED', 'Leave Days (Days)', 'Days'],
            ['UVDED', 'Unpaid Vacation (Days)', 'Days'],
            ['DDED', 'Disciplinary Deduction', 'Amount'],
            ['ODED', 'Other Deduction', 'Amount'],
            ['TADED', 'Total Absence (Days)', 'Days'],
            ['EODED', 'Shift Lateness/ Early Out (Hours)', 'Hours'],
        ]

        row = 0
        for arr in data:
            col = 0
            for data_col in arr:
                data_sheet.write(row, col, data_col)
                col += 1
            row += 1

        row = 0
        for record in self:
            for slip in record.slip_ids:
                col = 0
                row += 1
                external_id = record.env['ir.model.data'].search([
                    ('model', '=', 'hr.payslip'),  # The model you want the external ID for
                    ('res_id', '=', slip.id)  # The ID of the record
                ], limit=1)
                ex_id = external_id.name
                if not ex_id:
                    ex_id = f"hr_payslip_{slip.id}"  # You can customize the format of the external ID
                    record.env['ir.model.data'].create({
                        'name': ex_id,
                        'model': 'hr.payslip',
                        'res_id': slip.id,
                        'module': '__export__'
                    })
                    external_id = record.env['ir.model.data'].search([
                        ('model', '=', 'hr.payslip'),  # The model you want the external ID for
                        ('res_id', '=', slip.id)  # The ID of the record
                    ], limit=1)
                    ex_id = external_id.name
                payslips_sheet.write(row, 0, '__export__.' + ex_id)
                payslips_sheet.write(row, 1, slip.employee_id.barcode)
                payslips_sheet.write(row, 2, slip.name)
                payslips_sheet.write(row, 3, slip.employee_id.id)
                adj_sheet.write(row, col, slip.employee_id.name)
                col += 1
                adj_sheet.write(row, col, slip.employee_id.barcode)
                col += 1
                adj_sheet.write(row, col, slip.employee_id.company_id.name)

        adj_sheet.set_column(2, 30, 30)
        adj_sheet.write(0, 0, 'Employee')
        adj_sheet.write(0, 1, 'ID')
        adj_sheet.write(0, 2, 'Work Location')
        adj_sheet.data_validation(0, 3, 0, 30, {'validate': 'list',
                                                'source': '=Data!$B$1:$B$34'})
        payslips_sheet.write(0, 0, 'Payslip ID')
        payslips_sheet.write(0, 1, 'Badge')
        payslips_sheet.write(0, 2, 'Payslip Name')
        payslips_sheet.write(0, 3, 'Employee ID')

        payslips_sheet.autofit()
        data_sheet.autofit()
        adj_sheet.autofit()
        payslips_sheet.hide()
        data_sheet.hide()
        workbook.close()
        output.seek(0)

        # Convert the file to base64 to prepare it for download
        file_data = base64.b64encode(output.read())

        # Save the file in the model (or you can return it for immediate download)
        attachment = self.env['ir.attachment'].create({
            'name': 'Adjustments Sheet.xlsm',
            'type': 'binary',
            'datas': file_data,
            'store_fname': 'adjustments_sheet.xlsm',
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            'res_model': 'hr.payslip.run',
            'res_id': self.id,
        })

        # Return the download URL or redirect to it
        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/%s?download=true' % attachment.id,
            'target': 'self',
        }

    def export_adjustments_v2(self):
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})

        # workbook.add_vba_project(get_module_resource('employee_extinsion', 'static/src/bin/vbaProject.bin'))

        adj_sheet = workbook.add_worksheet('Adjustments')
        data_sheet = workbook.add_worksheet('Data')
        # payslips_sheet = workbook.add_worksheet('Payslips')

        data = [
            ['LDADD', 'Loan Disbursement Add', 'Amount'],
            ['PTADD', 'Part Time Payment', 'Amount'],
            ['BADD', 'Bonus Add', 'Amount'],
            ['PTSDADD', 'Part Time Sadiq Payment', 'Amount'],
            ['PTHOADD', 'Part Time Head Office Payment', 'Amount'],
            ['PTZHADD', 'Part Time Zahra Payment', 'Amount'],
            ['PTRDADD', 'Part Time Redha Payment', 'Amount'],
            ['PTHIADD', 'Part Time Halliburton Payment', 'Amount'],
            ['PTE5ADD', 'Part Time Express 05 Payment', 'Amount'],
            ['PTWEADD', 'Part Time Warehouse Payment', 'Amount'],
            ['PTM1ADD', 'Part Time M1 Payment', 'Amount'],
            ['PTM2ADD', 'Part Time M2 Payment', 'Amount'],
            ['PTM3ADD', 'Part Time M3 Payment', 'Amount'],
            ['PTM4ADD', 'Part Time M4 Payment', 'Amount'],
            ['PTM5ADD', 'Part Time M5 Payment', 'Amount'],
            ['PTM7ADD', 'Part Time M7 Payment', 'Amount'],
            ['PTM8ADD', 'Part Time M8 Payment', 'Amount'],
            ['OIADD', 'Other Income Payment', 'Amount'],
            ['VCADD', 'Vacation Compensation (Days)', 'Days'],
            ['OADD', 'Overtime Add (Hours)', 'Hours'],
            ['IOADD', 'Inventory Overtime (Hours)', 'Hours'],
            ['RMADD', 'Reimbursement', 'Amount'],
            ['SALAR', 'Salary Arrears', 'Amount'],
            ['CVDED', 'Cashier Variance', 'Amount'],
            ['FDED', 'Fine', 'Amount'],
            ['PLDED', 'Personal Loan', 'Amount'],
            ['LDDED', 'Leave Days (Days)', 'Days'],
            ['UVDED', 'Unpaid Vacation (Days)', 'Days'],
            ['DDED', 'Disciplinary Deduction', 'Amount'],
            ['ODED', 'Other Deduction', 'Amount'],
            ['TADED', 'Total Absence (Days)', 'Days'],
            ['EODED', 'Shift Lateness/ Early Out (Hours)', 'Hours'],
        ]

        row = 0
        for arr in data:
            col = 0
            for data_col in arr:
                data_sheet.write(row, col, data_col)
                col += 1
            row += 1

        row = 0
        for record in self:
            for slip in record.slip_ids:
                col = 0
                row += 1

                adj_sheet.write(row, col, slip.contract_id.id)
                col += 1
                adj_sheet.write(row, col, slip.id)
                col += 1
                adj_sheet.write(row, col, slip.date_from)
                col += 1
                adj_sheet.write(row, col, slip.date_to)
                col += 1

                adj_sheet.write(row, col, slip.employee_id.name)
                col += 1
                adj_sheet.write(row, col, slip.employee_id.barcode)
                col += 1
                adj_sheet.write(row, col, slip.employee_id.company_id.name)

        adj_sheet.set_column(2, 30, 30)
        adj_sheet.write(0, 0, 'contract_id')
        adj_sheet.write(0, 1, 'slip_id')
        adj_sheet.write(0, 2, 'date_from')
        adj_sheet.write(0, 3, 'date_to')
        date_format = workbook.add_format({'num_format': 'yyyy-mm-dd'})
        adj_sheet.set_column(2, 3, None, date_format)

        adj_sheet.write(0, 4, 'Employee')
        adj_sheet.write(0, 5, 'ID')
        adj_sheet.write(0, 6, 'Work Location')
        adj_sheet.data_validation(0, 7, 0, 30, {'validate': 'list',
                                                'source': '=Data!$B$1:$B$34'})

        data_sheet.autofit()
        adj_sheet.autofit()
        adj_sheet.set_column(0, 3, None, None, {"hidden": True})
        data_sheet.hide()
        workbook.close()
        output.seek(0)

        # Convert the file to base64 to prepare it for download
        file_data = base64.b64encode(output.read())

        # Save the file in the model (or you can return it for immediate download)
        attachment = self.env['ir.attachment'].create({
            'name': 'Adjustments Sheet.xlsx',
            'type': 'binary',
            'datas': file_data,
            'store_fname': 'adjustments_sheet.xlsx',
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            'res_model': 'hr.payslip.run',
            'res_id': self.id,
        })

        # Return the download URL or redirect to it
        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/%s?download=true' % attachment.id,
            'target': 'self',
        }
