{
    'name': "Gemaalam Details Modifier",

    'summary': """
        Modifier for Gemaalam Project""",

    'description': """
        Modifier for Gemaalam Project
    """,

    'author': "Randy S",
    'website': "http://www.yourcompany.com",

    'category': '',
    'version': '0.1',

    'depends': [
        'account',
        'purchase',
        'stock',
        'stock_account'
        ],

    'data': [
        'views/purchase_request.xml',
        'views/stock_picking_views.xml',
        'views/view_move_form.xml',
    ],
    'qweb': [
    ],

    'demo': [],
}
