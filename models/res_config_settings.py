# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    gosi_new_perc = fields.Float(string="GOSI (New System) Percentage", default=9.75, config_parameter='hr_contract.new_gosi_percent')
