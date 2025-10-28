from odoo import models, fields, api
import xlsxwriter
import openpyxl
import io
import base64
from odoo.exceptions import ValidationError
from collections import Counter

class HrPayslipBatchImport(models.TransientModel):
    _name = 'hr.payslip.run.import.wizard'
    _description = 'Batch Payslip Import'

    excel_file = fields.Binary(string="Excel File")

    records = fields.Many2one(
        'hr.payslip.run',
        string="Payslip Batch",
        required=True
    )

    select_rule = fields.Many2one('hr.salary.rule',
                                  string='Salary Rule', index=True,
                                  help="Choose Batch Rule",
                                  domain=[('rule_type', '!=', 'default')])

    is_checked = fields.Boolean(default=False,store=True)

    def export_sheet(self):
        # Import (EmpName,ID,WorkLocation)
        if self.select_rule:
            output = io.BytesIO()
            workbook = xlsxwriter.Workbook(output, {'in_memory': True})
            adj_sheet = workbook.add_worksheet('Adjustments')
            adj_sheet.write(0, 0, 'Employee')
            adj_sheet.write(0, 1, 'ID')
            adj_sheet.write(0, 2, 'Work Location')
            adj_sheet.write(0, 3, self.select_rule.rule_type)
            row = 0
            for slip in self.records.slip_ids:
                col = 0
                row += 1
                adj_sheet.write(row, col, slip.employee_id.name)
                col += 1
                adj_sheet.write(row, col, slip.employee_id.barcode)
                col += 1
                adj_sheet.write(row, col, slip.employee_id.company_id.name)

            adj_sheet.autofit()
            workbook.close()
            output.seek(0)

            # Convert the file to base64 to prepare it for download
            file_data = base64.b64encode(output.read())

            # Save the file in the model (or you can return it for immediate download)
            attachment = self.env['ir.attachment'].create({
                'name': 'Adjustments Sheet - ' + self.records.name + ' - ' + self.select_rule.name + '.xlsx',
                'type': 'binary',
                'datas': file_data,
                'store_fname': 'adjustments_sheet.xlsx',
                'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                'res_model': 'hr.payslip.run.import.wizard',
                'res_id': self.id,
            })

            # Return the download URL or redirect to it
            return {
                'type': 'ir.actions.act_url',
                'url': '/web/content/%s?download=true' % attachment.id,
                'target': 'self',
            }
        else:
            raise ValidationError("Select Adjustment Type")

    def check_date(self):
        if self.excel_file and self.select_rule:
            file_content = openpyxl.load_workbook(filename=io.BytesIO(base64.b64decode(self.excel_file)))
            sheet = file_content.active

            # Retrieve ID that on vacation
            badges_in_vacation = [
                slip.employee_id.barcode
                for slip in self.records.slip_ids
                if slip.employee_id.barcode and self.env['hr.payslip.input'].search_count([
                    ('payslip_id', '=', slip.id),
                    ('code', '=', 'VAC')
                ]) > 0
            ]


            # Retrieve ID
            all_badge_ids = [slip.employee_id.barcode for slip in self.records.slip_ids if slip.employee_id.barcode]

            # Check ID Exists
            badge_error = []
            value_error = []
            vacation_error = []
            all_badge = []
            passed = True
            for index, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
                badge = str(row[1])
                value = row[3]
                if badge not in all_badge_ids:
                    badge_error.append(badge)
                    passed = False
                else:
                    all_badge.append(badge)

                if badge in badges_in_vacation:
                    vacation_error.append(badge)
                    passed = False

                if value is not None:
                    try:
                        float(value)
                    except:
                        value_error.append(index)
                        passed = False

            # Count occurrences of each value
            value_counts = Counter(all_badge)

            # Ghassan Protection
            duplicates = {key: count for key, count in value_counts.items() if count > 1}
            if duplicates:
                passed = False

            # Passed Check open import
            if passed:
                self.is_checked = True
                return {
                    'type': 'ir.actions.act_window',
                    'res_model': self._name,
                    'res_id': self.id,
                    'name':'Payslip Batch Import Adjustments',
                    'view_mode': 'form',
                    'target': 'new',
                }

            else:
                self.is_checked = False
                bErr = ""
                vErr = ""
                vacErr = ""
                if len(badge_error) > 0:
                    blistErr = ", ".join(map(str, badge_error))
                    bErr = "These ID's is not on the Batch (" + blistErr + ")"
                if len(value_error) > 0:
                    vlistErr = ", ".join(map(str, value_error))
                    vErr = "The values in these rows is not a number (" + vlistErr + ")"
                if len(vacation_error) > 0:
                    vaclistErr = ", ".join(map(str, vacation_error))
                    vacErr = "These ID's Are in a Vacation (" + vaclistErr + ")"

                messages = ["Check Data Failed."]

                if bErr:
                    messages.append(str(bErr))
                if vErr:
                    messages.append(str(vErr))
                if vacErr:
                    messages.append(str(vacErr))
                if duplicates:
                    messages.append(f"Duplicated ID: {duplicates}")

                raise ValidationError("\n".join(messages))

        else:
            self.is_checked = False
            raise ValidationError(f"Select Excel File and Select Adjustment Type.")

    def import_excel_data(self):
        file_content = openpyxl.load_workbook(filename=io.BytesIO(base64.b64decode(self.excel_file)))
        sheet = file_content.active
        for index, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=1):
            badge = str(row[1])
            value = row[3]
            if value is not None:
                slip = self.env['hr.payslip'].search([
                    ('barcode', '=', badge),
                    ('payslip_run_id', '=', self.records.id)
                ], limit=1)

                payslipLine = {
                    'amount': value,
                    'slip': slip
                }

                self.import_payslip_line(payslipLine)

    def import_payslip_line(self, payslipLine):
        description = self.select_rule.name
        code = self.select_rule.code
        type = self.select_rule.rule_type.lower()
        amount = payslipLine['amount']
        slip = payslipLine['slip']
        date_from = slip.date_from
        date_to = slip.date_to
        contract_id = slip.contract_id
        if type == 'days':
            existing_code = self.env['hr.payslip.worked.days'].search([
                ('payslip_id', '=', slip.id),  # The model you want the external ID for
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
                    'contract_id': contract_id.id,
                    'payslip_id': slip.id,
                    'sequence': 10,
                })
        elif type == 'hours':
            existing_code = self.env['hr.payslip.worked.days'].search([
                ('payslip_id', '=', slip.id),  # The model you want the external ID for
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
                    'contract_id': contract_id.id,
                    'payslip_id': slip.id,
                    'sequence': 10,
                })
        elif type == 'amount':
            existing_code = self.env['hr.payslip.input'].search([
                ('payslip_id', '=', slip.id),  # The model you want the external ID for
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
                    'contract_id': contract_id.id,
                    'payslip_id': slip.id,
                    'sequence': 10,
                })
        slip.action_compute_sheet()