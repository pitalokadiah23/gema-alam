{
    'name': "Gemaalam Sipuuh",

    'summary': """
        Gemaalam Sipuuh""",

    'description': """
        Gemaalam Sipuuh
    """,

    'author': "Hashmicro/Raehan",
    'website': "http://www.yourcompany.com",

    'category': 'Uncategorized',
    'version': '0.1',

    'depends': [
        'base',
        'stock',
        'product',
        'equip3_general_features',
        'equip3_inventory_masterdata',
        'equip3_inventory_operation',
        ],

    'data': [
        'security/ir.model.access.csv',
        'data/sequence.xml',
        'views/sipuuh.xml',
        'views/pdf_sipuuh.xml',
        'views/sipuuh_export_wizard.xml',
        'views/import_data.xml',
    ],
    'qweb': [
    ],

    'demo': [],
}
