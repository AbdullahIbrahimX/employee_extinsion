
from odoo import models, fields, api

class CompanyProfileExt(models.Model):
    _inherit = 'res.company'
    shortcut_name = fields.Char(string='Shortcut Name',store=True)