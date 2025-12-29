{
    'name': "Gemaalam Purchase",

    'summary': """
        Purchase module modification for Gemaalam Project""",

    'description': """
        Inventory module modification for Gemaalam Project
    """,

    'author': "Hashmicro/Raehan",
    'website': "http://www.yourcompany.com",

    'category': 'Uncategorized',
    'version': '0.2',

    'depends': [
        'base',
        'stock',
        'purchase',
        'equip3_purchase_masterdata',
        'equip3_purchase_operation',
        'equip3_purchase_other_operation',
        'equip3_purchase_report',
        'purchase_request',
        'equip3_purchase_asset',
        'maintenance',
        'gemaalam_mod_inventory',
        'gemaalam_mod_accounting',
        ],

    'data': [
        'views/purchase_request.xml',
        'views/purchase_request_wizard.xml',
        'views/purchase_order_report_modifier.xml',
        'views/res_company.xml',
        'views/purchase_report.xml'
    ],
    'qweb': [
    ],

    'demo': [],
}
