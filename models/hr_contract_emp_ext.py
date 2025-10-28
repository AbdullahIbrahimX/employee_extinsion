from odoo import models, fields, api
from odoo.api import onchange
from odoo.exceptions import ValidationError
from datetime import datetime
from dateutil.relativedelta import relativedelta

from odoo.tools.populate import compute


class HrContractEmpExt(models.Model):
    _inherit = 'hr.contract'
    # state = fields.Selection(selection_add=[('trial', 'Trial Period'), ('open',)])

    tp_status = fields.Boolean(string="Trial Period Status", default=False)
    tp_status_text = fields.Char(string="Trial Period Status", compute='_compute_tp_status_text')
    yos_date_desc = fields.Char(string="Years Of Service", compute="_compute_yos")
    tp_date_desc = fields.Char(string="Trial Period Remaining", compute="_compute_trial_period_remaining")
    tp_len_date = fields.Date()

    x_Housing_Allowance = fields.Monetary(string="Housing Allowance",
                                          compute='_compute_housing',
                                          help="Housing Allowance",
                                          store=True,
                                          tracking=True)
    x_Eligible_Housing_Allowance = fields.Boolean(string="Eligible to Housing")

    x_Agreed_Housing_Allowance = fields.Boolean(string="Agreed to Housing")

    x_Transport_Allowance = fields.Monetary(string="Transport Allowance",
                                            compute='_compute_Transport',
                                            help="Transport Allowance",
                                            store=True,
                                            tracking=True)

    x_Eligible_Transport_Allowance = fields.Boolean(string="Eligible to Transport")

    x_Agreed_Transport_Allowance = fields.Boolean(string="Agreed to Transport")

    x_Food_Allowance = fields.Monetary(string="Food Allowance",
                                       help="Food Allowance", store=True,
                                       tracking=True)
    x_Mobile_Allowances = fields.Monetary(string="Mobile Allowance",
                                          help="Mobile Allowance", store=True,
                                          tracking=True)
    x_Self_Car_Allowance = fields.Monetary(string="Self Car Allowance",
                                           help="Self Car Allowance", store=True,
                                           tracking=True)
    x_Bonus = fields.Monetary(string="Bonus",
                              help="Bonus", store=True,
                              tracking=True)
    x_Part_Time = fields.Monetary(string="Part Time",
                                  help="Part Time", store=True,
                                  tracking=True)
    x_Iqama_Benefit = fields.Monetary(string="Iqama Benefit",
                                      help="Iqama Benefit", store=True,
                                      tracking=True)
    x_Air_Ticket_Benefit = fields.Monetary(string="Air Ticket Benefit",
                                           help="Air Ticket Benefit", store=True,
                                           tracking=True)
    x_Medical_inc_Benefit = fields.Monetary(string="Medical inc. Benefit",
                                            help="Medical inc. Benefit", store=True,
                                            tracking=True)
    x_Vaction_Cost = fields.Monetary(string="Vaction Cost",
                                     compute='_compute_vaction_cost',
                                     help="Vaction Cost")
    x_EOS = fields.Monetary(string="EOS", compute='_compute_EOS', help="EOS")

    gross = fields.Monetary(strings="Gross", compute='_compute_Gross', help="Gross", readonly=True)
    company_gosi = fields.Monetary(strings="Company GOSI", compute="_compute_company_gosi", help="Company GOSI Expense",
                                   readonly=True)
    gosi = fields.Monetary(strings="Employee GOSI", compute="_compute_gosi", help="Employee GOSI Expense",
                           readonly=True)
    c2c = fields.Monetary(strings="C2C", compute="_compute_c2c", help="Employee Cost",
                          readonly=True)

    package_history = fields.One2many(comodel_name='hr.contract.package.tracker', inverse_name='contract_id',
                                      string='History')
    last_package_history = fields.One2many(comodel_name='hr.contract.package.tracker', inverse_name='contract_id',
                                           string="Last Package Change", compute="_compute_last_package_history",
                                           store=False)
    show_difference_only = fields.Boolean(store=False)
    their_no_history = fields.Boolean(default=True)

    gosi_config_type = fields.Selection([
        ('old', 'Old System'),
        ('new', 'New System'), ], default='old', string='GOSI Type', store=True)
    gosi_perc = fields.Float(string="GOSI percentage", compute="_get_gosi_perc", readonly=True)
    gosi_config_subscription = fields.Monetary(string='Subscription Override', store=True)

    cost_alloc_market=fields.Float(string="Market",store=True)
    cost_alloc_mfi=fields.Float(string="MFI",store=True)
    cost_alloc_water=fields.Float(string="Water",store=True)
    cost_alloc_mfc=fields.Float(string="MFC",store=True)
    cost_alloc_holding=fields.Float(string="Holding",store=True)

    x_contract_vcation_type = fields.Selection([
        ('21', '21'),
        ('30', '30'), ], string='Vcation Days', store=True)

    x_assigned_company = fields.Selection([
        ('Muntazah Markets Co', 'Muntazah Markets Co'),
        ('Muntazah Food Co', 'Muntazah Food Co'),
        ('Muntazah Food Industry', 'Muntazah Food Industry'),
        ('Alkhair Water', 'Alkhair Water'),
    ], string='Assigned Company', store=True, default='Muntazah Markets Co')

    x_commercial_registration = fields.Selection([
        ('Market (2062008483)', 'Market (2062008483)'),
        ('Food (2062023502)', 'Food (2062023502)'),
    ], string='Commercial Registration', store=True, default='Market (2062008483)')

    r_name = fields.Selection([
        ("-", "-"),
        ('أسواق المنتزه للمقاولات فرع شركة أسواق المنتزه', 'أسواق المنتزه للمقاولات فرع شركة أسواق المنتزه'),
        ('شركة أسواق المنتزه شركة شخص واحد مساهمة مقفلة', 'شركة أسواق المنتزه شركة شخص واحد مساهمة مقفلة'),
        ('أسواق المنتزه فرع شركة أسواق المنتزه', 'أسواق المنتزه فرع شركة أسواق المنتزه'),
        ('شركة أسواق المنتزه فرع شركة أسواق المنتزه مساهمة مقفلة',
         'شركة أسواق المنتزه فرع شركة أسواق المنتزه مساهمة مقفلة'),
        ('شركة أسواق المنتزه فرع شركة أسواق المنتزه مساهمة مقفلة',
         'شركة أسواق المنتزه فرع شركة أسواق المنتزه مساهمة مقفلة'),
        ('فرع شركة أسواق المنتزه مساهمة مقفلة', 'فرع شركة أسواق المنتزه مساهمة مقفلة'),
        ('شركة أسواق المنتزة مساهمة مقفلة', 'شركة أسواق المنتزة مساهمة مقفلة'),
        ('شركة أسواق المنتزة مساهمة مقفلة', 'شركة أسواق المنتزة مساهمة مقفلة'),
        ('شركة المنتزه الغذائية شركة شخص واحد مساهمة مقفلة', 'شركة المنتزه الغذائية شركة شخص واحد مساهمة مقفلة'),
        ('فرع شركة أسواق المنتزه مساهمة مقفلة', 'فرع شركة أسواق المنتزه مساهمة مقفلة'),
        ('مستودعات شركة أسواق المنتزه', 'مستودعات شركة أسواق المنتزه'),
        ('مصنع شركة المنتزه للصناعات الغذائية', 'مصنع شركة المنتزه للصناعات الغذائية'),
        ('مزرعة شركة المنتزه القابضة', 'مزرعة شركة المنتزه القابضة'),
        ('منتزه الغذاء', 'منتزه الغذاء'),
        ('شركة اليم العالي للاسماك', 'شركة اليم العالي للاسماك'),
    ], string='Record Name', compute='_compute_record_name', store=True, default='')

    r_branch = fields.Selection([
        ("-", "-"),
        ('المقاولات والصيانة', 'المقاولات والصيانة'),
        ('الادارة', 'الادارة'),
        ('M1', 'M1'),
        ('M2', 'M2'),
        ('M3', 'M3'),
        ('M4 , M5', 'M4 , M5'),
        ('الرضا', 'الرضا'),
        ('الزهراء', 'الزهراء'),
        ('الغذائية', 'الغذائية'),
        ('الصادق', 'الصادق'),
        ('المستودعات', 'المستودعات'),
        ('المصنع', 'المصنع'),
        ('المزرعة', 'المزرعة'),
        ('الغذاء', 'الغذاء'),
    ], string='Branch Name', compute='_compute_record_name', store=True, default='')

    r_GOSI_NO = fields.Selection([
        ("-", "-"),
        ('597124317', '597124317'),
        ('502300687', '502300687'),
        ('593277372', '593277372'),
        ('596752411', '596752411'),
        ('597062133', '597062133'),
        ('597287151', '597287151'),
        ('592635364', '592635364'),
        ('592323729', '592323729'),
        ('508400500', '508400500'),
        ('654163480', '654163480'),
        ('596752950', '596752950'),
        ('592959852', '592959852'),
        ('600054929', '600054929'),
        ('596310613', '596310613'),
    ], string='GOSI No', store=True, inverse='_inverse_GOSI_NO', default='')

    r_700_NO = fields.Selection([
        ("-", "-"),
        ('7011980724', '7011980724'),
        ('7001542542', '7001542542'),
        ('7006495183', '7006495183'),
        ('7006738491', '7006738491'),
        ('7012012568', '7012012568'),
        ('7002544117', '7002544117'),
        ('7007009595', '7007009595'),
        ('7013186429', '7013186429'),
        ('7021664276', '7021664276'),
        ('7001884159', '7001884159'),
        ('7013856062', '7013856062'),
        ('7013172858', '7013172858'),
        ('7006610468', '7006610468'),
    ], string='700 No', store=True, inverse='_inverse_700_NO', default='')

    r_Qiwa_NO = fields.Selection([
        ("-", "-"),
        ('4-1162627', '4-1162627'),
        ('4-3364', '4-3364'),
        ('4-3373', '4-3373'),
        ('4-97212', '4-97212'),
        ('4-1293192', '4-1293192'),
        ('4-1962779', '4-1962779'),
        ('4-3367', '4-3367'),
        ('4-3369', '4-3369'),
        ('4-1053760', '4-1053760'),
        ('4-30926', '4-30926'),
        ('4-4066030','4-4066030'),
        ('4-1138507', '4-1138507'),
        ('4-1169761', '4-1169761'),
        ('4-1668519', '4-1668519'),
        ('4-4005873', '4-4005873'),
    ], string='Qiwa_NO', store=True, inverse='_inverse_Qiwa_NO', default='')

    @api.model
    def create(self, vals):
        if not vals.get('tp_len_date') and vals.get('date_start'):
            vals['tp_len_date'] = datetime.fromisoformat(vals['date_start']) + relativedelta(months=3)
            today = datetime.today()
            if vals['tp_len_date'] > today:
                vals['tp_status'] = True
            else:
                vals['tp_status'] = False
        return super(HrContractEmpExt, self).create(vals)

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
    def _compute_vaction_cost(self):
        for record in self:
            # Gross/30 * Balance (Option Bala
            gross = record.wage + record.x_Housing_Allowance + record.x_Transport_Allowance + record.x_Food_Allowance + record.x_Mobile_Allowances + record.other_allowance + record.x_Self_Car_Allowance
            record['x_Vaction_Cost'] = gross / 11

    @api.depends('wage', 'x_Housing_Allowance', 'x_Transport_Allowance', 'x_Food_Allowance', 'x_Mobile_Allowances',
                 'other_allowance', 'x_Self_Car_Allowance', 'x_Bonus', 'x_Part_Time')
    def _compute_Gross(self):
        for record in self:
            # Gross/30 * Balance (Option Bala
            gross = (record.wage + record.x_Housing_Allowance + record.x_Transport_Allowance + record.x_Food_Allowance
                     + record.x_Mobile_Allowances + record.other_allowance + record.x_Self_Car_Allowance + record.x_Part_Time)
            record.gross = gross

    @api.depends('wage', 'x_Housing_Allowance', 'struct_id')
    def _compute_company_gosi(self):
        for record in self:
            percentage = 0
            code = record.struct_id.code
            if code == 'BASE':
                percentage = 11.75 / 100
            elif code == 'BSNSW':
                percentage = 2 / 100
            elif code == 'Saudi Hazards':
                percentage = 2 / 100

            record.company_gosi = (record.wage + record.x_Housing_Allowance) * percentage

    @api.depends('wage', 'x_Housing_Allowance', 'struct_id')
    def _compute_gosi(self):
        for record in self:
            percentage = 0
            code = record.struct_id.code
            if code == 'BASE':
                percentage = 9.75 / 100

            record.gosi = (record.wage + record.x_Housing_Allowance) * percentage

    @api.depends('x_Iqama_Benefit', 'x_Air_Ticket_Benefit', 'x_Medical_inc_Benefit', 'x_Vaction_Cost', 'gross',
                 'company_gosi', 'gosi', 'x_EOS')
    def _compute_c2c(self):
        for record in self:
            record.c2c = (record.gross + record.gosi + record.company_gosi +
                          record.x_Iqama_Benefit + record.x_Air_Ticket_Benefit + record.x_Medical_inc_Benefit +
                          record.x_Vaction_Cost + record.x_EOS)

    @api.depends('date_start', 'wage', 'x_Housing_Allowance', 'x_Transport_Allowance', 'x_Food_Allowance',
                 'x_Mobile_Allowances', 'other_allowance', 'x_Self_Car_Allowance', 'x_Bonus', 'x_Part_Time')
    def _compute_EOS(self):
        for record in self:
            dateObj = datetime
            gross = record.wage + record.x_Housing_Allowance + record.x_Transport_Allowance + record.x_Food_Allowance + record.x_Mobile_Allowances + record.other_allowance + record.x_Self_Car_Allowance

            years_difference = dateObj.now().year - record.date_start.year

            if (dateObj.now().month, dateObj.now().day) < (record.date_start.month, record.date_start.day):
                years_difference -= 1

            if years_difference >= 5:
                record['x_EOS'] = gross / 12
            else:
                record['x_EOS'] = gross / 12 / 2

    @api.depends('gosi_config_type')
    def _get_gosi_perc(self):
        for rec in self:
            if rec.gosi_config_type:
                params = self.env['ir.config_parameter'].sudo()
                new_gosi_perc = float(params.get_param('hr_contract.new_gosi_percent'))
                if rec.gosi_config_type == 'old':
                    rec.gosi_perc = 9.75
                if rec.gosi_config_type == 'new':
                    rec.gosi_perc = new_gosi_perc
            else:
                rec.gosi_perc = 9.75

    list_branch = ['المقاولات والصيانة', 'الادارة', 'M1', 'M2', 'M3', 'M4 , M5', 'الرضا', 'الزهراء', 'الغذائية',
                   'الصادق','المستودعات', 'المصنع', 'المزرعة', 'الغذاء', '-']
    list_GOSI_NO = ['597124317', '502300687', '593277372', '596752411', '597062133', '597287151', '592635364',
                    '592323729', '508400500', '596752950','654163480', '592959852', '600054929', '596310613', '-']
    list_700_NO = ['7011980724', '7001542542', '7006495183', '7006738491', '7012012568', '7002544117',
                   '7007009595', '7013186429', '7001884159', '7013856062','7021664276', '7013172858', '', '7006610468', '-']
    list_Qiwa_NO = ['4-1162627', '4-3364', '4-3373', '4-97212', '4-1293192', '4-1962779', '4-3367', '4-3369',
                    '4-1053760', '4-30926','4-4066030', '4-1138507', '4-1169761', '4-1668519', '4-4005873']
    list_name = [
        'أسواق المنتزه للمقاولات فرع شركة أسواق المنتزه',
        'شركة أسواق المنتزه شركة شخص واحد مساهمة مقفلة',
        'أسواق المنتزه فرع شركة أسواق المنتزه',
        'شركة أسواق المنتزه فرع شركة أسواق المنتزه مساهمة مقفلة',
        'شركة أسواق المنتزه فرع شركة أسواق المنتزه مساهمة مقفلة',
        'فرع شركة أسواق المنتزه مساهمة مقفلة',
        'شركة أسواق المنتزة مساهمة مقفلة',
        'شركة أسواق المنتزة مساهمة مقفلة',
        'شركة المنتزه الغذائية شركة شخص واحد مساهمة مقفلة',
        'فرع شركة أسواق المنتزه مساهمة مقفلة',
        'مستودعات شركة أسواق المنتزه',
        'مصنع شركة المنتزه للصناعات الغذائية',
        'مزرعة شركة المنتزه القابضة',
        'منتزه الغذاء',
        'شركة اليم العالي للاسماك']

    @api.depends('r_Qiwa_NO')
    def _compute_record_name(self):
        for record in self:
            if record.r_Qiwa_NO in record.list_Qiwa_NO:
                index = record.list_Qiwa_NO.index(record.r_Qiwa_NO)
                record.r_branch = record.list_branch[index]
                record.r_name = record.list_name[index]
            else:
                record.r_branch = "-"
                record.r_name = "-"

    @api.onchange('r_GOSI_NO')
    def _inverse_GOSI_NO(self):
        for record in self:
            if record.r_GOSI_NO in record.list_GOSI_NO:
                index = record.list_GOSI_NO.index(record.r_GOSI_NO)
                record.r_Qiwa_NO = record.list_Qiwa_NO[index]
                record.r_700_NO = record.list_700_NO[index]

    @api.onchange('r_700_NO')
    def _inverse_700_NO(self):
        for record in self:
            if record.r_700_NO in record.list_700_NO:
                index = record.list_700_NO.index(record.r_700_NO)
                record.r_Qiwa_NO = record.list_Qiwa_NO[index]
                record.r_GOSI_NO = record.list_GOSI_NO[index]

    @api.onchange('r_Qiwa_NO')
    def _inverse_Qiwa_NO(self):
        for record in self:
            if record.r_Qiwa_NO in record.list_Qiwa_NO:
                index = record.list_Qiwa_NO.index(record.r_Qiwa_NO)
                record.r_GOSI_NO = record.list_GOSI_NO[index]
                record.r_700_NO = record.list_700_NO[index]

    # Trial Period Function
    @api.model
    def update_trial_in_records(self):
        """ Update existing records to set `date_field = date_start + 3 months` if empty. """
        records = self.search([('tp_status', '=', False)])
        today = datetime.today()
        for record in records:
            record.tp_len_date = record.date_start + relativedelta(months=3)
            if record.tp_len_date > today.date():
                record.tp_status = True
            else:
                record.tp_status = False

    @api.depends('tp_len_date')
    def _compute_trial_period_remaining(self):
        """ Compute countdown based on today's date and date_field. """
        today = datetime.today().date()
        for record in self:
            if record.tp_len_date:
                if record.tp_len_date > today:
                    delta = relativedelta(record.tp_len_date, today)
                    parts = []
                    if delta.years:
                        parts.append(f"{delta.years} year{'s' if delta.years > 1 else ''}")
                    if delta.months:
                        parts.append(f"{delta.months} month{'s' if delta.months > 1 else ''}")
                    if delta.days:
                        parts.append(f"{delta.days} day{'s' if delta.days > 1 else ''}")

                    record.tp_date_desc = "" + " and ".join(
                        parts) if parts else "Today is the End Of Trial Period!"

                elif record.tp_len_date < today:
                    delta = relativedelta(today, record.tp_len_date)
                    parts = []
                    if delta.years:
                        parts.append(f"{delta.years} year{'s' if delta.years > 1 else ''}")
                    if delta.months:
                        parts.append(f"{delta.months} month{'s' if delta.months > 1 else ''}")
                    if delta.days:
                        parts.append(f"{delta.days} day{'s' if delta.days > 1 else ''}")

                    record.tp_date_desc = "Passed by: " + " and ".join(
                        parts) if parts else "Today was the End Of Trial Period!!"

                else:
                    record.tp_date_desc = "Today is the End Of Trial Period!!"
            else:
                record.tp_date_desc = "No target date set"

    @api.depends('date_start')
    def _compute_yos(self):
        """ Compute countdown based on today's date and date_field. """
        today = datetime.today()
        for record in self:
            if record.date_start:
                delta = relativedelta(today, record.date_start)
                parts = []
                if delta.years:
                    parts.append(f"{delta.years} year{'s' if delta.years > 1 else ''}")
                if delta.months:
                    parts.append(f"{delta.months} month{'s' if delta.months > 1 else ''}")
                if delta.days:
                    parts.append(f"{delta.days} day{'s' if delta.days > 1 else ''}")

                record.yos_date_desc = " and ".join(
                    parts) if parts else "Today"
            else:
                record.yos_date_desc = "-"

    @api.depends('tp_status')
    def _compute_tp_status_text(self):
        for record in self:
            if record.tp_status:
                record.tp_status_text = "In Trial"
            else:
                record.tp_status_text = "Ended Trial"

    def notify_trial_end(self):
        records = self.search([('tp_status', '=', True)])
        users = self.env.ref('hr.group_hr_manager').users
        today = datetime.today().date()
        for record in records:
            remaining_days = (record.tp_len_date - today).days
            if remaining_days == 15 or remaining_days == 7 or remaining_days == 0:
                for user in users:
                    # self.activity_schedule('employee_extinsion.mail_act_hr_trial_notify',user_id=user.id,note=f'Employee {record.name} in {record.company_id.name} has {remaining_days} left in his trial period')
                    record.schedule_activity(
                        user.id,
                        "Reminder: Trial Period End",
                        f"Employee {record.name} in {record.company_id.name} has {remaining_days} days left in his trial period",
                        today
                    )

    def action_open_trial_config(self):
        action = self.env['ir.actions.actions']._for_xml_id('employee_extinsion.action_hr_extend_trial_wizard')
        action['context'] = {
            'default_record_id': self.id,
            'default_new_date': self.tp_len_date
        }
        return action

        # Package Configuration

    def action_add_config(self):
        action = self.env['ir.actions.actions']._for_xml_id('employee_extinsion.configure_package_wizard_action')
        action['context'] = {'default_contract_id': self.id}
        return action

    def action_show_history(self):
        return {
            'type': 'ir.actions.act_window',
            'name': 'Package History',
            'res_model': 'hr.contract.package.tracker',
            'view_mode': 'tree',
            'view_id': self.env.ref('employee_extinsion.hr_contract_package_tracker_view_tree').id,
            'domain': [('contract_id', '=', self.id)],  # Filtering condition
            'context': {'group_by': 'date'},  # Grouping condition
            'target': 'current',  # Opens in the current window
        }

    def _compute_last_package_history(self):
        for record in self:
            if record.package_history:
                record.their_no_history = False
                last_increment_date = max(record.package_history.mapped('date'))
                record.last_package_history = record.package_history.filtered(lambda r: r.date == last_increment_date)
                if record.show_difference_only:
                    record.last_package_history = record.last_package_history.filtered(lambda r: r.difference != 0)
            else:
                record.last_package_history = False

    def schedule_activity(self, user_id, summary, note, deadline):
        """ Create a scheduled activity for a user """
        activity_type = self.env.ref('mail.mail_activity_data_todo').id  # To-Do activity

        self.env['mail.activity'].create({
            'activity_type_id': activity_type,
            'res_model_id': self.env['ir.model']._get_id(self._name),  # Model reference
            'res_id': self.id,  # Related record ID
            'summary': summary,  # Activity title
            'note': note,  # Activity message
            'user_id': user_id,  # Assigned user
            'date_deadline': deadline,  # Due date
        })
