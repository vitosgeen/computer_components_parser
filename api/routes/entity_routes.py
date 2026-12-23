from flask import Response, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity

import services.entity_service
import services.parts_service

# URL -> table; the URLs use dashes, the tables underscores
ENTITY_URLS = {'motherboard-list': 'motherboards', 'cpus': 'cpus', 'memories': 'memories', 'storage-devices': 'storage_devices'}
LINK_URLS = {'motherboard-cpu': 'motherboard_cpu', 'motherboard-memory': 'motherboard_memory',
             'motherboard-storage-device': 'motherboard_storage_device'}


# routes for the part entities (cpus, memories, storage devices) and their links to motherboards, and for the parts
# without links: graphics cards, power supplies, cases and coolers
class EntityRoutes:
    def __init__(self, app, entity_service, parts_service, config):
        self.app = app
        self.entity_service = entity_service
        self.parts_service = parts_service
        self.config = config
        self.init_routes()

    def init_routes(self):
        @self.app.route('/<any("motherboard-list", cpus, memories, "storage-devices", "motherboard-cpu", "motherboard-memory", '
                        '"motherboard-storage-device"):name>', methods=['GET'])
        @jwt_required()
        def entity_page(name):
            if get_jwt_identity() != self.config.USER_LOGIN:
                return Response('Invalid user', 401)
            table = ENTITY_URLS.get(name) or LINK_URLS[name]
            return jsonify(self.entity_service.page(table, request.args.get('limit'), request.args.get('offset')))

        @self.app.route('/<any("graphics-cards", "power-supplies", cases, coolers):name>', methods=['GET'])
        @jwt_required()
        def parts_page(name):
            if get_jwt_identity() != self.config.USER_LOGIN:
                return Response('Invalid user', 401)
            return jsonify(self.parts_service.page(name, request.args.get('limit'), request.args.get('offset')))

        @self.app.route('/cpus/<int:cpu_id>/compatible', methods=['GET'])
        @jwt_required()
        def cpu_compatible(cpu_id):
            if get_jwt_identity() != self.config.USER_LOGIN:
                return Response('Invalid user', 401)
            result = self.entity_service.cpu_compatible(cpu_id)
            if result is None:
                return jsonify({'error': 'cpu not found'}), 404
            return jsonify(result)


def openapi_paths():
    """OpenAPI paths and schemas of these routes, merged into /openapi.json."""
    paging = [
        {'name': 'limit', 'in': 'query', 'description': f'Rows per page (max {services.entity_service.MAX_LIMIT})',
         'schema': {'type': 'integer', 'default': 100}},
        {'name': 'offset', 'in': 'query', 'description': 'Rows to skip', 'schema': {'type': 'integer', 'default': 0}},
    ]
    descriptions = {
        'motherboard-list': 'Motherboards, one row each, with the fields for picking parts (socket, chipset, form factor, memory type, '
                            'DIMM slots, max memory). `id` = motherboards_item.id = `mb_item_id` in the link tables.',
        'cpus': 'CPUs. `key` is brand + model ("INTEL|13900K") and is the same in every list; `id` stays the same between rebuilds.',
        'memories': 'Memory modules and kits. `key` is vendor + part number + size; `type` (DDR4/DDR5) comes from the motherboard when the list has none.',
        'storage-devices': 'Storage devices (M.2 / SATA / U.2 SSDs, HDDs, USB storage). `key` is vendor + model.',
        'motherboard-cpu': 'Which CPU is validated on which motherboard (`mb_item_id` = motherboards_item.id), with the stepping and BIOS it was validated with.',
        'motherboard-memory': 'Which memory is validated on which motherboard, with the speed it ran at and the validated DIMM counts.',
        'motherboard-storage-device': 'Which storage device is validated on which motherboard.',
        'graphics-cards': 'Graphics cards. `link` is the key; sizes are in mm, `psu_w` is the power supply the manufacturer recommends.',
        'power-supplies': 'Power supplies. `link` is the key; a number of connectors is null if the page does not list them.',
        'cases': 'Cases. `link` is the key; `max_*_mm` is the longest part that surely fits, null if it is not stated.',
        'coolers': 'CPU coolers. `link` is the key; `radiator_mm` is of a liquid cooler, `height_mm` of an air cooler. If `sockets` '
                   'has none of a processor maker, it is not known whether its processors fit.',
    }
    schemas = {}
    paths = {}
    tables = {url: services.entity_service.ENTITY_TABLES.get(table) or services.entity_service.LINK_TABLES[table]
              for url, table in {**ENTITY_URLS, **LINK_URLS}.items()}
    tables.update({url: services.parts_service.columns(url) for url in services.parts_service.PARTS})
    for url, columns in tables.items():
        schema_name = ''.join(part.capitalize() for part in (ENTITY_URLS.get(url) or url).replace('_', '-').split('-'))
        schemas[schema_name] = {'type': 'object', 'properties': {column: {} for column in columns}}
        paths['/' + url] = {'get': {
            'summary': descriptions[url],
            'security': [{'bearerAuth': []}],
            'parameters': paging,
            'responses': {
                '200': {'description': 'One page', 'content': {'application/json': {'schema': {
                    'type': 'object',
                    'properties': {
                        'data': {'type': 'array', 'items': {'$ref': f'#/components/schemas/{schema_name}'}},
                        'total': {'type': 'integer'}, 'limit': {'type': 'integer'}, 'offset': {'type': 'integer'},
                    }}}}},
                '401': {'description': 'Missing or invalid access token'},
            },
        }}
    paths['/cpus/{cpu_id}/compatible'] = {'get': {
        'summary': 'A CPU with the motherboards validated with it and the memory and storage validated on those motherboards '
                   '(`motherboards` on a memory or storage row = on how many of those boards it was validated).',
        'security': [{'bearerAuth': []}],
        'parameters': [{'name': 'cpu_id', 'in': 'path', 'required': True, 'schema': {'type': 'integer'}}],
        'responses': {'200': {'description': 'Compatible parts'}, '404': {'description': 'No such CPU'},
                      '401': {'description': 'Missing or invalid access token'}},
    }}
    return paths, schemas
