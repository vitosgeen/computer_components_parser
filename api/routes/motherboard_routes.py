from flask import Flask, Response, jsonify, request
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity



def with_entity_routes(spec):
    # the part entity endpoints are described next to their routes. Imported here, not at the top:
    # this module is also imported by the parser (main.py), where the API's own modules ("routes",
    # "services") are not on the import path; /openapi.json is only served by api/main.py, where they are.
    import routes.entity_routes
    paths, schemas = routes.entity_routes.openapi_paths()
    spec['paths'].update(paths)
    spec['components']['schemas'].update(schemas)
    return spec

# routes for the motherboard controllers
class MotherboardRoutes:
    def __init__(self, app, motherboard_controller, config):
        self.config = config
        self.app = app
        self.motherboard_controller = motherboard_controller
        self.init_routes()

    def init_routes(self):
        self.login_route()

        @self.app.route('/docs', methods=['GET'])
        def docs():
            return Response(
                '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Computer Components API Documentation</title>
    <link rel="stylesheet" href="https://unpkg.com/swagger-ui-dist@5/swagger-ui.css">
</head>
<body>
    <div id="swagger-ui"></div>
    <script src="https://unpkg.com/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
    <script>
        window.onload = () => {
            SwaggerUIBundle({
                url: "/openapi.json",
                dom_id: "#swagger-ui",
                presets: [SwaggerUIBundle.presets.apis],
                layout: "BaseLayout"
            });
        };
    </script>
</body>
</html>''',
                mimetype='text/html',
            )

        @self.app.route('/openapi.json', methods=['GET'])
        def openapi_spec():
            return jsonify(with_entity_routes({
                'openapi': '3.0.3',
                'info': {
                    'title': 'Computer Components API',
                    'version': '1.0.0',
                },
                'servers': [{'url': '/'}],
                'paths': {
                    '/login': {
                        'get': {
                            'summary': 'Get the login form',
                            'responses': {
                                '200': {
                                    'description': 'Login form',
                                    'content': {
                                        'text/html': {
                                            'schema': {'type': 'string'},
                                        },
                                    },
                                },
                            },
                        },
                        'post': {
                            'summary': 'Create an access token',
                            'requestBody': {
                                'required': True,
                                'content': {
                                    'application/json': {
                                        'schema': {
                                            '$ref': '#/components/schemas/LoginRequest',
                                        },
                                    },
                                    'application/x-www-form-urlencoded': {
                                        'schema': {
                                            '$ref': '#/components/schemas/LoginRequest',
                                        },
                                    },
                                },
                            },
                            'responses': {
                                '200': {
                                    'description': 'Access token created',
                                    'content': {
                                        'application/json': {
                                            'schema': {
                                                'type': 'object',
                                                'properties': {
                                                    'access_token': {'type': 'string'},
                                                },
                                                'required': ['access_token'],
                                            },
                                        },
                                    },
                                },
                                '401': {'description': 'Invalid login'},
                            },
                        },
                    },
                    '/motherboards': {
                        'get': {
                            'summary': 'List motherboards and their details',
                            'security': [{'bearerAuth': []}],
                            'parameters': [
                                {
                                    'name': 'limit',
                                    'in': 'query',
                                    'description': 'Maximum number of motherboards to return',
                                    'schema': {'type': 'integer', 'default': 1},
                                },
                                {
                                    'name': 'offset',
                                    'in': 'query',
                                    'description': 'Number of motherboards to skip',
                                    'schema': {'type': 'integer', 'default': 0},
                                },
                            ],
                            'responses': {
                                '200': {
                                    'description': 'Motherboard data',
                                    'content': {
                                        'application/json': {
                                            'schema': {
                                                'type': 'object',
                                                'properties': {
                                                    'data': {
                                                        'type': 'object',
                                                        'properties': {
                                                            'motherboards_item': {
                                                                'type': 'array',
                                                                'items': {
                                                                    '$ref': '#/components/schemas/Motherboard',
                                                                },
                                                            },
                                                            'motherboards_overview': {
                                                                'type': 'array',
                                                                'items': {
                                                                    '$ref': '#/components/schemas/MotherboardDetail',
                                                                },
                                                            },
                                                            'motherboards_techspec': {
                                                                'type': 'array',
                                                                'items': {
                                                                    '$ref': '#/components/schemas/MotherboardDetail',
                                                                },
                                                            },
                                                            'motherboards_support': {
                                                                'type': 'array',
                                                                'items': {
                                                                    '$ref': '#/components/schemas/MotherboardSupport',
                                                                },
                                                            },
                                                        },
                                                    },
                                                },
                                            },
                                        },
                                    },
                                },
                                '401': {'description': 'Missing or invalid access token'},
                            },
                        },
                    },
                },
                'components': {
                    'securitySchemes': {
                        'bearerAuth': {
                            'type': 'http',
                            'scheme': 'bearer',
                            'bearerFormat': 'JWT',
                        },
                    },
                    'schemas': {
                        'LoginRequest': {
                            'type': 'object',
                            'required': ['username', 'password'],
                            'properties': {
                                'username': {'type': 'string'},
                                'password': {'type': 'string'},
                            },
                        },
                        'Motherboard': {
                            'type': 'object',
                            'properties': {
                                'id': {'type': 'integer'},
                                'orig_id': {'type': 'string'},
                                'title': {'type': 'string'},
                                'price': {
                                    'anyOf': [
                                        {'type': 'number'},
                                        {'type': 'string', 'nullable': True},
                                    ],
                                },
                                'link': {'type': 'string'},
                                'description': {'type': 'string'},
                                'category': {'type': 'string'},
                                'manufacturer': {'type': 'string'},
                            },
                        },
                        'MotherboardDetail': {
                            'type': 'object',
                            'properties': {
                                'id': {'type': 'integer'},
                                'mb_item_id': {'type': 'integer'},
                                'type': {'type': 'string'},
                                'text': {'type': 'string'},
                                'updated_at': {'type': 'string', 'nullable': True},
                            },
                        },
                        'MotherboardSupport': {
                            'allOf': [
                                {'$ref': '#/components/schemas/MotherboardDetail'},
                                {
                                    'type': 'object',
                                    'properties': {
                                        'data': {},
                                    },
                                },
                            ],
                        },
                    },
                },
            }))

        @self.app.route('/motherboards', methods=['GET'])
        @jwt_required()
        def get_all_motherboards():
            current_user = get_jwt_identity()
            # if unknown user
            if current_user != self.config.USER_LOGIN:
                return Response('Invalid user', 401)
            # get query parameters
            limit = request.args.get('limit')
            offset = request.args.get('offset')
            if limit is None:
                limit = 1
            if offset is None:
                offset = 0
                
            mb = self.motherboard_controller.get_all_motherboards(limit, offset)

            return jsonify(mb)
        
        # redirect 404 to the login page
        @self.app.errorhandler(404)
        def page_not_found(e):
            # 301 redirect Moved Permanently
            return self.render_template('login.html'), 301
        
        
    def login_route(self):
        @self.app.route('/login', methods=['GET'])
        def loginForm():
            # get the login form from the templates/login.html file
            return self.render_template('login.html')
        @self.app.route('/login', methods=['POST'])
        def login():
            if not request.json:
                username = request.form.get('username', None)
                password = request.form.get('password', None)
            else:
                username = request.json.get('username', None)
                password = request.json.get('password', None)
            if username != self.config.USER_LOGIN or password != self.config.USER_PASSWORD:
                return Response('Invalid login', 401)
            access_token = create_access_token(identity=username)
            return jsonify(access_token=access_token)
            
    def render_template(self, template_name):
        with open('templates/' + template_name, 'r') as f:
            return f.read()