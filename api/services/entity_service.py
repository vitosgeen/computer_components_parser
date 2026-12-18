# service for the part entities (cpus, memories, storage_devices) and their links to motherboards
MAX_LIMIT = 1000
MAX_ID = 2 ** 63 - 1  # the largest integer SQLite takes

# table, its columns in the order they are returned
ENTITY_TABLES = {
    'motherboards': ['id', 'manufacturer', 'platform', 'name', 'model', 'socket', 'chipset', 'form_factor', 'memory_type',
                     'memory_slots', 'max_memory_gb', 'image', 'link', 'price', 'created_at', 'updated_at'],
    'cpus': ['id', 'key', 'brand', 'series', 'model', 'name', 'socket', 'cores', 'frequency', 'tdp', 'l2', 'l3', 'created_at', 'updated_at'],
    'memories': ['id', 'key', 'vendor', 'part_number', 'size', 'modules', 'module_gb', 'total_gb', 'type', 'speed', 'ss_ds', 'chip', 'timing', 'voltage', 'xmp_expo', 'created_at', 'updated_at'],
    'storage_devices': ['id', 'key', 'vendor', 'model', 'type', 'interface', 'size', 'created_at', 'updated_at'],
}
LINK_TABLES = {
    'motherboard_cpu': ['mb_item_id', 'cpu_id', 'stepping', 'bios', 'note'],
    'motherboard_memory': ['mb_item_id', 'memory_id', 'run_speed', 'dimm', 'note'],
    'motherboard_storage_device': ['mb_item_id', 'storage_device_id'],
}


class EntityService:
    def __init__(self, db):
        self.db = db

    def page(self, table, limit, offset):
        """One page of an entity or link table, ordered so that paging is stable."""
        columns = ENTITY_TABLES.get(table) or LINK_TABLES[table]
        order = 'id' if table in ENTITY_TABLES else ', '.join(columns[:2])
        limit, offset = clamp(limit, 100), clamp(offset, 0, MAX_ID)
        rows = self.db.conn.execute(f'SELECT {", ".join(columns)} FROM {table} ORDER BY {order} LIMIT ? OFFSET ?',
                                      (limit, offset)).fetchall()
        total = self.db.conn.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
        return {'data': [dict(row) for row in rows], 'total': total, 'limit': limit, 'offset': offset}

    def cpu_compatible(self, cpu_id):
        """The CPU, the motherboards validated with it, and the memory and storage validated on those boards
        (each with the number of those boards it was validated on). None if there is no such CPU."""
        if cpu_id > MAX_ID:
            return None
        cpu = self.db.conn.execute(f'SELECT {", ".join(ENTITY_TABLES["cpus"])} FROM cpus WHERE id = ?', (cpu_id,)).fetchone()
        if cpu is None:
            return None
        motherboards = self.db.conn.execute(
            f'SELECT {", ".join("b." + c for c in ENTITY_TABLES["motherboards"])}, l.stepping, l.bios, l.note '
            'FROM motherboard_cpu l JOIN motherboards b ON b.id = l.mb_item_id WHERE l.cpu_id = ? ORDER BY b.id',
            (cpu_id,)).fetchall()
        memories = self.db.conn.execute(
            f'SELECT {", ".join("m." + c for c in ENTITY_TABLES["memories"])}, COUNT(*) AS motherboards '
            'FROM motherboard_cpu c JOIN motherboard_memory l ON l.mb_item_id = c.mb_item_id JOIN memories m ON m.id = l.memory_id '
            'WHERE c.cpu_id = ? GROUP BY m.id ORDER BY motherboards DESC, m.id', (cpu_id,)).fetchall()
        storage_devices = self.db.conn.execute(
            f'SELECT {", ".join("d." + c for c in ENTITY_TABLES["storage_devices"])}, COUNT(*) AS motherboards '
            'FROM motherboard_cpu c JOIN motherboard_storage_device l ON l.mb_item_id = c.mb_item_id '
            'JOIN storage_devices d ON d.id = l.storage_device_id '
            'WHERE c.cpu_id = ? GROUP BY d.id ORDER BY motherboards DESC, d.id', (cpu_id,)).fetchall()
        return {'data': {
            'cpu': dict(cpu),
            'motherboards': [dict(row) for row in motherboards],
            'memories': [dict(row) for row in memories],
            'storage_devices': [dict(row) for row in storage_devices],
        }}


def clamp(value, default, maximum=MAX_LIMIT):
    try:
        value = int(value)
    except (TypeError, ValueError):
        return default
    value = max(value, 0)
    return min(value, maximum) if maximum is not None else value
