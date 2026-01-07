{
    'name': "Gemaalam Accounting Modifier",

    'summary': """
        Accounting module modification for Gemaalam Project""",

    'description': """
        Accounting module modification for Gemaalam Project
    """,

    'author': "Hashmicro/Herry Agustianto",
    'website': "http://www.yourcompany.com",

    'category': 'Uncategorized',
    'version': '1.0.3',

    'depends': [
        'base',
        'account',
        'stock',
        'stock_account',
        'equip3_accounting_masterdata',
        'equip3_accounting_operation',
        'dynamic_accounts_report',
        'equip3_accounting_reports',
        'general_template',
        'equip3_accounting_salepurchase_operation',
        'equip3_accounting_asset',
        ],

    'data': [
        'views/account_move_view.xml',
        'views/account_multipayment_view.xml',
        'views/asset.xml',
        'report/invoice_template.xml',
        'report/account_asset_report_views.xml',
        'wizard/equip3_reporting_asset_wizard_view.xml',
        'data/rule.xml',
    ],
    'qweb': [
        'static/src/xml/*.xml',
    ],

    'demo': [],
}
