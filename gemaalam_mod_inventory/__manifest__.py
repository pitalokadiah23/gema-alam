{
    'name': "Gemaalam Inventory Modifier",

    'summary': """
        Inventory module modification for Gemaalam Project""",

    'description': """
        Inventory module modification for Gemaalam Project
    """,

    'author': "Hashmicro/Raehan",
    'website': "http://www.yourcompany.com",

    'category': 'Uncategorized',
    'version': '0.4',

    'depends': [
        'purchase',
        'account',
        'product',
        'stock',
        'stock_account',
        'general_template',
        'equip3_general_features',
        'equip3_inventory_masterdata',
        'equip3_inventory_operation',
        'equip3_inventory_reports',
        'equip3_accounting_masterdata',
        'equip3_accounting_salepurchase_operation',
        ],

    'data': [
        'security/rule_material_request_line.xml',
        'views/template_product.xml',
        'views/stock_picking_views.xml',
        'views/internal_transfer.xml',
        'views/account_move.xml',
        'views/modifier_report_invoices.xml',
        'views/stock_report.xml',
        'views/inventory_action_report_inherit.xml'
    ],
    'qweb': [
    ],

    'demo': [],
}
