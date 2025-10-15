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
    'version': '0.1',

    'depends': [
        'stock',
        'purchase',
        'equip3_purchase_masterdata',
        'equip3_purchase_operation',
        'equip3_purchase_other_operation',
        'purchase_request',
        'equip3_purchase_asset',
        'maintenance',
        'gemaalam_mod_inventory',
        ],

    'data': [
        'views/purchase_request.xml',
        'views/purchase_order_report_modifier.xml',
    ],
    'qweb': [
    ],

    'demo': [],
}
