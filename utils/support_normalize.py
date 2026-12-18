# One format for ASUS CPU / memory / device support rows.
# Rows came from three sources over time (Chrome table scraping, the QVL API, the flat CPU list API),
# each with its own key names. The Laravel app reads one set of keys, so old rows are rewritten to it.
import json

import utils.utils

# old key -> current key (current keys are the column titles the QVL API uses)
MEMORY_KEYS = {
    "XMP/EXPO Support": "XMP/EXPO",
    "RAM Module Speed (Max)": "RAM Speed",
    "Supported Speed": "Run Speed",
    "Socket Support": "DIMM",
}
MEMORY_ORDER = ["Vendors", "Part No.", "Size", "XMP/EXPO", "RAM Speed", "Run Speed", "SS/DS",
                "Chip Brand", "Timing", "Voltage", "DIMM", "Remark"]

DEVICE_KEYS = {
    "DIMM Type": "Type",
}
DEVICE_ORDER = ["Device Type", "Type", "Vendor", "Model", "Interface/mode"]

CPU_PARSED_KEYS = ["CPU No.", "Processor", "Frequency", "Wattage", "L2", "L3", "Core", "Stepping",
                   "Socket", "Hyper-Threading", "Details"]


def normalize_support_data(type, data):
    """Return the row in the current format (a new dict); unknown keys are kept."""
    if not isinstance(data, dict):
        return data
    if type == "cpu":
        return normalize_cpu(data)
    if type == "memory":
        return ordered(rename(data, MEMORY_KEYS), MEMORY_ORDER)
    if type == "device":
        return ordered(rename(data, DEVICE_KEYS), DEVICE_ORDER)
    return data


def normalize_cpu(data):
    # structured rows (QVL API) already have the fields; flat rows carry them inside "CPU"
    if "CPU" not in data:
        return data
    cpu = (data["CPU"] or "").strip()
    row = {"CPU": cpu}
    row.update(utils.utils.parse_cpu_string(cpu))
    for key, value in data.items():
        # earlier parsed fields are replaced by the current parse; everything else is kept
        if key and key not in row and key not in CPU_PARSED_KEYS:
            row[key] = value
    return row


def rename(data, keys):
    return {keys.get(key, key): value for key, value in data.items()}


def ordered(data, order):
    row = {key: data[key] for key in order if key in data}
    row.update({key: value for key, value in data.items() if key not in row})
    return row


def normalize_stored_supports(db, manufacturer):
    """Rewrite the stored support rows of one manufacturer to the current format.
    A row whose new form already exists for the same board is deleted instead of duplicated."""
    rows = db.cursor.execute(
        'SELECT s.id, s.mb_item_id, s.type, s.data FROM motherboard_supports s '
        'JOIN motherboard_items i ON i.id = s.mb_item_id WHERE i.manufacturer = ? ORDER BY s.id',
        (manufacturer,)).fetchall()
    updated = deleted = 0
    for row in rows:
        try:
            data = json.loads(row['data'])
        except (TypeError, ValueError):
            continue
        new_data = json.dumps(normalize_support_data(row['type'], data))
        if new_data == row['data']:
            continue
        exists = db.cursor.execute(
            'SELECT id FROM motherboard_supports WHERE mb_item_id = ? AND type = ? AND data = ? AND id != ?',
            (row['mb_item_id'], row['type'], new_data, row['id'])).fetchone()
        if exists:
            db.cursor.execute('DELETE FROM motherboard_supports WHERE id = ?', (row['id'],))
            deleted += 1
        else:
            db.cursor.execute('UPDATE motherboard_supports SET data = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
                              (new_data, row['id']))
            updated += 1
    db.conn.commit()
    print(f"normalize_stored_supports: {manufacturer}: {updated} rows rewritten, {deleted} duplicates removed")
    return updated, deleted
