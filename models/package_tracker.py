from datetime import datetime
from odoo import models, fields, api

class HrContractPackage(models.Model):
    _name="hr.contract.package.tracker"
    _description="History for the employee Package"
    date = fields.Date(default=datetime.now())
    contract_id = fields.Many2one('hr.contract')
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
    currency_id = fields.Many2one(string="Currency", related='company_id.currency_id', readonly=True)
    package_line = fields.Char(string="Line")
    old_value = fields.Monetary()
    new_value = fields.Monetary()
    difference = fields.Monetary(compute='_compute_difference', store=True)

    @api.depends('old_value','new_value')
    def _compute_difference(self):
        for record in self:
            record.difference = record.new_value - record.old_value
