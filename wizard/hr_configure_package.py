from odoo import models, fields, api
import datetime


class HrContractIncreaseWizard(models.TransientModel):
    _name = "hr.contract.increase.wizard"
    _description = "Increase Salary Wizard"
    contract_id = fields.Many2one('hr.contract')
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
    currency_id = fields.Many2one(string="Currency", related='company_id.currency_id', readonly=True)
    wage = fields.Monetary(string="Wage", help="Basic")
    x_Housing_Allowance = fields.Monetary(string="Housing Allowance",
                                          store=True,
                                          readonly=False,
                                          compute='_compute_housing',
                                          help="Housing Allowance")
    x_Eligible_Housing_Allowance = fields.Boolean(string="Eligible to Housing")
    x_Agreed_Housing_Allowance = fields.Boolean(string="Agreed to Housing")
    x_Transport_Allowance = fields.Monetary(string="Transport Allowance",
                                            store=True,
                                            readonly=False,
                                            compute='_compute_Transport',
                                            help="Transport Allowance")
    x_Eligible_Transport_Allowance = fields.Boolean(string="Eligible to Transport")
    x_Agreed_Transport_Allowance = fields.Boolean(string="Agreed to Transport")
    x_Food_Allowance = fields.Monetary(string="Food Allowance", help="Food Allowance")
    x_Mobile_Allowances = fields.Monetary(string="Mobile Allowance", help="Mobile Allowance")
    x_Self_Car_Allowance = fields.Monetary(string="Self Car Allowance", help="Self Car Allowance")
    x_Bonus = fields.Monetary(string="Bonus", help="Bonus")
    x_Part_Time = fields.Monetary(string="Part Time", help="Part Time")
    other_allowance = fields.Monetary(string="Other Allowance", help="Other Allowance")
    x_Iqama_Benefit = fields.Monetary(string="Iqama Benefit", help="Iqama Benefit")
    x_Air_Ticket_Benefit = fields.Monetary(string="Air Ticket Benefit", help="Air Ticket Benefit")
    x_Medical_inc_Benefit = fields.Monetary(string="Medical inc. Benefit", help="Medical inc. Benefit")
    gross = fields.Monetary(strings="New Gross", compute='_compute_Gross', help="Gross", readonly=True)
    old_gross = fields.Monetary(strings="Old Gross", readonly=True)
    percentage = fields.Float(string='Difference Percentage', readonly=True)
    first_run = fields.Boolean(store=True,default=True)

    @api.model
    def default_get(self, fields):
        res = super(HrContractIncreaseWizard, self).default_get(fields)
        default_contract_id = self.env.context.get('default_contract_id')
        if default_contract_id:
            contract = self.env['hr.contract'].browse(default_contract_id)
            old_gross = (contract.wage + contract.x_Housing_Allowance + contract.x_Transport_Allowance + contract.x_Food_Allowance
                     + contract.x_Mobile_Allowances + contract.other_allowance + contract.x_Self_Car_Allowance + contract.x_Part_Time)

            res.update({
                'wage': contract.wage,
                'x_Housing_Allowance': contract.x_Housing_Allowance,
                "x_Eligible_Housing_Allowance": contract.x_Eligible_Housing_Allowance,
                "x_Agreed_Housing_Allowance": contract.x_Agreed_Housing_Allowance,
                "x_Transport_Allowance": contract.x_Transport_Allowance,
                "x_Eligible_Transport_Allowance": contract.x_Eligible_Transport_Allowance,
                "x_Agreed_Transport_Allowance": contract.x_Agreed_Transport_Allowance,
                "x_Food_Allowance": contract.x_Food_Allowance,
                "x_Mobile_Allowances": contract.x_Mobile_Allowances,
                "x_Self_Car_Allowance": contract.x_Self_Car_Allowance,
                "x_Bonus": contract.x_Bonus,
                "x_Part_Time": contract.x_Part_Time,
                "other_allowance": contract.other_allowance,
                "x_Iqama_Benefit": contract.x_Iqama_Benefit,
                "x_Air_Ticket_Benefit": contract.x_Air_Ticket_Benefit,
                "x_Medical_inc_Benefit": contract.x_Medical_inc_Benefit,
                "old_gross":old_gross
            })
        return res

    @api.depends('wage', 'x_Eligible_Housing_Allowance')
    def _compute_housing(self):
        for record in self:
            if record.x_Eligible_Housing_Allowance:
                record['x_Housing_Allowance'] = record.wage * 0.25

    @api.depends('wage', 'x_Eligible_Transport_Allowance')
    def _compute_Transport(self):
        for record in self:
            if record.x_Eligible_Transport_Allowance:
                record['x_Transport_Allowance'] = record.wage * 0.1

    @api.depends('wage', 'x_Housing_Allowance', 'x_Transport_Allowance', 'x_Food_Allowance', 'x_Mobile_Allowances',
                 'other_allowance', 'x_Self_Car_Allowance', 'x_Bonus', 'x_Part_Time')
    def _compute_Gross(self):
        for record in self:
            # Gross/30 * Balance (Option Bala
            gross = (record.wage + record.x_Housing_Allowance + record.x_Transport_Allowance + record.x_Food_Allowance
                     + record.x_Mobile_Allowances + record.other_allowance + record.x_Self_Car_Allowance + record.x_Part_Time)
            record.gross = gross
            diff = record.gross - record.old_gross
            if diff != 0:
                record.percentage = diff / record.old_gross


    def action_increase(self):
        for record in self:
            contract = record.contract_id
            values_to_insert = [
                {'contract_id': contract.id,
                 'package_line': 'Basic', 'old_value': contract.wage, 'new_value': record.wage},
                {'contract_id': contract.id,
                 'package_line': 'Housing Allowance', 'old_value': contract.x_Housing_Allowance,
                 'new_value': record.x_Housing_Allowance},
                {'contract_id': contract.id,
                 'package_line': 'Transport Allowance', 'old_value': contract.x_Transport_Allowance,
                 'new_value': record.x_Transport_Allowance},
                {'contract_id': contract.id,
                 'package_line': 'Food Allowance', 'old_value': contract.x_Food_Allowance,
                 'new_value': record.x_Food_Allowance},
                {'contract_id': contract.id,
                 'package_line': 'Mobile Allowances', 'old_value': contract.x_Mobile_Allowances,
                 'new_value': record.x_Mobile_Allowances},
                {'contract_id': contract.id,
                 'package_line': 'Self Car Allowance', 'old_value': contract.x_Self_Car_Allowance,
                 'new_value': record.x_Self_Car_Allowance},
                {'contract_id': contract.id,
                 'package_line': 'Part Time', 'old_value': contract.x_Part_Time,
                 'new_value': record.x_Part_Time},
                {'contract_id': contract.id,
                 'package_line': 'Other allowance', 'old_value': contract.other_allowance,
                 'new_value': record.other_allowance},
                {'contract_id': contract.id,
                 'package_line': 'Iqama Benefit', 'old_value': contract.x_Iqama_Benefit,
                 'new_value': record.x_Iqama_Benefit},
                {'contract_id': contract.id,
                 'package_line': 'Air Ticket', 'old_value': contract.x_Air_Ticket_Benefit,
                 'new_value': record.x_Air_Ticket_Benefit},
                {'contract_id': contract.id,
                 'package_line': 'Medical Incurance', 'old_value': contract.x_Medical_inc_Benefit,
                 'new_value': record.x_Medical_inc_Benefit},
            ]

            for value in values_to_insert:
                self.env['hr.contract.package.tracker'].create(value)
            contractEnv = self.env['hr.contract'].browse(contract.id)
            contractEnv.write({
                'wage': record.wage,
                'x_Housing_Allowance': record.x_Housing_Allowance,
                "x_Eligible_Housing_Allowance": record.x_Eligible_Housing_Allowance,
                "x_Transport_Allowance": record.x_Transport_Allowance,
                "x_Eligible_Transport_Allowance": record.x_Eligible_Transport_Allowance,
                "x_Food_Allowance": record.x_Food_Allowance,
                "x_Mobile_Allowances": record.x_Mobile_Allowances,
                "x_Self_Car_Allowance": record.x_Self_Car_Allowance,
                "x_Bonus": record.x_Bonus,
                "x_Part_Time": record.x_Part_Time,
                "other_allowance": record.other_allowance,
                "x_Iqama_Benefit": record.x_Iqama_Benefit,
                "x_Air_Ticket_Benefit": record.x_Air_Ticket_Benefit,
                "x_Medical_inc_Benefit": record.x_Medical_inc_Benefit,
            })


    def action_cancel(self):
        return
