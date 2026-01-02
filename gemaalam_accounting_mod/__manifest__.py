{
    'name': "Gemaalam Accounting Modifier V2",

    'summary': """
        Accounting module modification for Gemaalam Project""",

    'description': """
        Accounting module modification for Gemaalam Project
    """,

    'author': "Hashmicro/Felis",
    'website': "http://www.yourcompany.com",

    'category': 'Uncategorized',
    'version': '1.0.2',

    'depends': ['equip3_accounting_pettycash', 'equip3_accounting_salepurchase_operation','equip3_accounting_reports','equip3_discount_with_tax'],

    'data': [
        'security/ir.model.access.csv',
        'views/bill_reference_view.xml',
        'views/account_move_view.xml',
        'views/account_internal_transfer_view.xml',
        'wizard/account_pettycash_wizard.xml',
    ],
    'qweb': [],

    'demo': [],
}
