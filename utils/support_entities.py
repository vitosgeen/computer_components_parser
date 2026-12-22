# Builds the entity tables (motherboards, cpus, memories, storage_devices) and the links between them
# (motherboard_cpu, motherboard_memory, motherboard_storage_device) from motherboard_supports.
#
# motherboard_supports keeps the rows as the manufacturer sites give them (one JSON per board and part,
# with different keys per site). Here every part is stored once, matched by a natural key, so that
# "which boards take this CPU" and "which memory works on those boards" are plain joins.
#
# The build is a full recompute and is safe to run any number of times:
#  - an entity keeps its id between runs (rows are matched by `key`); its fields are refreshed;
#  - the link tables are replaced as a whole;
#  - entities no motherboard links to any more are deleted.
import json
import html
import re
from collections import Counter, OrderedDict

import utils.utils

CPU_FIELDS = ["brand", "series", "model", "name", "socket", "cores", "frequency", "tdp", "l2", "l3"]
MEMORY_FIELDS = ["vendor", "part_number", "size", "modules", "module_gb", "total_gb", "type", "speed", "ss_ds", "chip", "timing", "voltage", "xmp_expo"]
STORAGE_FIELDS = ["vendor", "model", "type", "interface", "size"]

# device types in the lists that are not storage
NOT_STORAGE_TYPES = {"controller cards", "raid controller card"}


def build_support_entities(db):
    # read row by row (millions of rows), on a cursor of its own
    supports = db.conn.cursor().execute(
        'SELECT s.id, s.mb_item_id, s.type, s.data, i.category FROM motherboard_supports s '
        'JOIN motherboard_items i ON i.id = s.mb_item_id ORDER BY s.id')
    board_sockets = {board: socket_name(text) for board, text in first_value_by_board(db, 'cpu_socket').items()}
    # boards without memory techspecs (EVGA): the type their socket has
    described = boards_with_memory_techspec(db)
    board_memory_types = {board: SOCKET_MEMORY_TYPES.get(socket) for board, socket in board_sockets.items() if board not in described}
    board_memory_types.update(memory_types_by_board(db))

    cpus, memories, storages = OrderedDict(), OrderedDict(), OrderedDict()
    cpu_links, memory_links, storage_links = {}, {}, {}
    cpu_boards = {}  # CPU key -> {socket: boards whose lists give the CPU this socket}

    for row in supports:
        try:
            data = json.loads(row['data'])
        except (TypeError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        mb_item_id = row['mb_item_id']
        if row['type'] == 'cpu':
            part = cpu_from_row(data, row['category'], board_sockets.get(mb_item_id))
            if part:
                entity, link = part
                merge(cpus, entity)
                cpu_boards.setdefault(entity['key'], {}).setdefault(entity['socket'], set()).add(mb_item_id)
                merge_link(cpu_links, (mb_item_id, entity['key']), link)
        elif row['type'] == 'memory':
            part = memory_from_row(data, board_memory_types.get(mb_item_id))
            if part:
                entity, link = part
                merge(memories, entity)
                merge_link(memory_links, (mb_item_id, entity['key']), link)
        elif row['type'] == 'device':
            entity = storage_from_row(data)
            if entity:
                merge(storages, entity)
                storage_links.setdefault((mb_item_id, entity['key']), {})

    dropped = drop_impossible_cpu_links(cpus, cpu_links, cpu_boards, board_sockets)
    if dropped:
        print(f"build_support_entities: {len(dropped)} CPU links dropped, the CPU has another socket:",
              ', '.join(f"{key} ({n})" for key, n in Counter(key for _, key in dropped).most_common(10)))
    cpu_ids = save_entities(db, 'cpus', CPU_FIELDS, cpus)
    memory_ids = save_entities(db, 'memories', MEMORY_FIELDS, memories)
    storage_ids = save_entities(db, 'storage_devices', STORAGE_FIELDS, storages)

    save_links(db, 'motherboard_cpu', 'cpu_id', ['stepping', 'bios', 'note'], cpu_links, cpu_ids)
    save_links(db, 'motherboard_memory', 'memory_id', ['run_speed', 'dimm', 'note'], memory_links, memory_ids)
    save_links(db, 'motherboard_storage_device', 'storage_device_id', [], storage_links, storage_ids)

    removed = {
        'cpus': delete_unlinked(db, 'cpus', 'motherboard_cpu', 'cpu_id'),
        'memories': delete_unlinked(db, 'memories', 'motherboard_memory', 'memory_id'),
        'storage_devices': delete_unlinked(db, 'storage_devices', 'motherboard_storage_device', 'storage_device_id'),
    }
    motherboards = build_motherboards(db)
    db.conn.commit()
    print(f"build_support_entities: {motherboards} motherboards, {len(cpus)} cpus / {len(cpu_links)} links, "
          f"{len(memories)} memories / {len(memory_links)} links, "
          f"{len(storages)} storage devices / {len(storage_links)} links; unlinked removed: {removed}")
    return {'motherboards': motherboards, 'cpus': len(cpus), 'memories': len(memories), 'storage_devices': len(storages)}


# ---------- CPU ----------

def drop_impossible_cpu_links(cpus, cpu_links, cpu_boards, board_sockets):
    """Typing errors of the lists: the i9-10900T (LGA1200 in every other list) among the CPUs of LGA1700 boards.
    A CPU row without a socket takes the one of its board, so the socket on most boards is the right one.
    Only Intel's LGA sockets: none of them takes the CPUs of another, while AM3 CPUs fit AM2+ and AM3+ boards."""
    usual_sockets = {}
    for key, sockets in cpu_boards.items():
        counts = sorted(((len(boards), socket) for socket, boards in sockets.items() if re.fullmatch(r'LGA\d{3,4}', socket or '')), reverse=True)
        # few boards prove nothing
        if len(counts) > 1 and counts[0][0] >= 5 and counts[0][0] > 2 * counts[1][0]:
            usual_sockets[key] = counts[0][1]
            cpus[key]['socket'] = counts[0][1]
    dropped = [(mb_item_id, key) for mb_item_id, key in cpu_links
               if key in usual_sockets and re.fullmatch(r'LGA\d{3,4}', board_sockets.get(mb_item_id) or '')
               and board_sockets[mb_item_id] != usual_sockets[key]]
    for link in dropped:
        del cpu_links[link]
    return dropped


def cpu_from_row(data, category, board_socket):
    """(entity, link) from one CPU support row, or None. Handles:
    ASUS QVL   {"Processor": "Core™ i9", "CPU No.": "i9-14900K", "Frequency", "Wattage", "L3", "Core", "Stepping", "Validated since BIOS"}
    ASUS flat  {"CPU": "...", "CPU No.": "Core i5-4440", "Processor": "Core", ... "Validated since BIOS", "Validated since PCB", "Note"}
    ASRock     {"Socket": "1700", "Family": "Core i9", "Number"/"Model": "i9-13900(B0)", "Power", "Core": <code name>,
                "Frequency", "Cache"/"L2 Cache"/"L3 Cache", "CPU Rev.", "Validated BIOS"}
    MSI        {"Processor": "Ultra 7", "Core Name", "CPU No": "U7-270K Plus", "CPU Speed", "L2", "L3", "Stepping",
                "Wattage", "GPU", "Result": <BIOS file "7E32v2A0.zip">}"""
    if "Family" in data:
        series = data.get("Family")
        number = data.get("Model") or data.get("Number")
        cores = None  # ASRock "Core" is the code name ("Raptor Lake-S")
        frequency, tdp = data.get("Frequency"), data.get("Power")
        l2 = data.get("L2 Cache")
        l3 = data.get("L3 Cache") or data.get("Cache")
        socket = socket_name(data.get("Socket"))
        bios = data.get("Validated BIOS") or data.get("Bootable since BIOS")
        note = None
    elif "BIOS edition" in data:
        # COLORFUL {"Supplier": "Intel", "CPU Model": "I5-14400" / "Ultra 9-285T" / "Ryzen 9 9950X3D2" / "300", "Frequency": "4.3GHz",
        #           "L3 Cache": "192MB", "GPU Frequency", "Core Name", "Process": "4nm", "Stepping", "Wattage", "BCLK", "BIOS edition": "1007"}
        vendor = clean_text(data.get("Supplier"))
        category = vendor if vendor in ('Intel', 'AMD') else category
        number = re.sub(r'^I(?=[3579]-)', 'i', clean_text(data.get("CPU Model")) or '').replace('I4-9400', 'i5-9400')
        number = re.sub(r'^Ryzen(?=\d)', 'Ryzen ', number)                             # "Ryzen3 5300GT"
        number = re.sub(r'(?i)^(G\d{4}T?)\s+(Celeron|Pentium)$', r'\2 \1', number)     # "G5900 Celeron"
        number = re.sub(r'(?<!PRO )\b(4[3467]50GE?)$', r'PRO \1', number)              # only made as PRO
        family = re.match(r'(?:(i[3579]|Ultra [3579])-|(Ryzen (?:AI )?[3579])\s)', number)
        series = (f"Core {family.group(1)}" if family.group(1) else family.group(2)) if family else None
        cores, l2, note, socket = None, None, None, None
        frequency, tdp, l3 = data.get("Frequency"), data.get("Wattage"), data.get("L3 Cache")
        bios = data.get("BIOS edition")
    elif "CPUModel" in data:
        # GALAX {"Name": "Core i5" / "RYZEN 5" / "A-Series" / "A8", "Model": "Alderlake", "CPUModel": "i5-12400" / "3600" / "A10-5800K" / "9600",
        #        "TDPW": "65" / "65W"}; in a few rows "Model" and "CPUModel" are swapped, or the name is of the row above
        number, code_name = clean_text(data.get("CPUModel")) or '', clean_text(data.get("Model")) or ''
        if not re.search(r'\d', number) and re.search(r'\d', code_name):
            number, code_name = code_name, number
        number = re.sub(r'^U([3579])-', r'Ultra \1-', re.sub(r'^(?=[3579]-)', 'i', number))  # "U9-285K", "5-7400T"
        number = re.sub(r'^(A\d{1,2}) PRO-', r'\1-', number)                                # "A10 PRO-7800B" = "A10-7800B"
        number = re.sub(r'(?<=\d)x$', 'X', number)
        series = re.sub(r'^RYZEN\b', 'Ryzen', clean_text(data.get("Name")) or '')
        family = re.match(r'(i[3579]|Ultra [3579])-', number)
        if family:
            series = f"Core {family.group(1)}"
        elif re.match(r'A\d{1,2}-', number):
            series = number
        elif re.fullmatch(r'A\d{1,2}', series):
            series = number = f"{series}-{number}"  # "A8" + "9600" -> "A8-9600"
        cores, frequency, l2, l3, note, bios = None, None, None, None, None, None
        socket = 'FM2' if code_name in ('Trinity', 'Richland') else None  # in the lists of FM2+ boards
        tdp = re.sub(r'^(\d+)$', r'\1W', clean_text(data.get("TDPW")) or '')
    elif "CPU Model" in data:
        # GIGABYTE {"Vendor": "AMD", "CPU Model": "Ryzen 9 5950X" / "Core i9-11900K" / "Xeon E3-1220v3",
        #           "Cores/ Thread": "16C/32T", "Frequency", "L2 Cache", "L3 Cache", "Stepping", "Wattage",
        #           "Since BIOS Version": "F1", "Socket": "AM4" / "1200"}
        series = None
        vendor = clean_text(data.get("Vendor"))
        category = vendor if vendor in ('Intel', 'AMD') else category
        # "Xeon E3-1220v3" / "E3-1285Lv3": the version as in the other lists ("E3-1285L V3")
        number = re.sub(r'(?i)(\d[A-Z]?)v(\d)$', r'\1 V\2', clean_text(data.get("CPU Model")) or '')
        cores = re.match(r'\s*(\d{1,3})\s*C', clean_text(data.get("Cores/ Thread")) or '', re.I)
        cores = cores.group(1) if cores else None
        frequency, tdp = data.get("Frequency"), data.get("Wattage")
        l2, l3 = data.get("L2 Cache"), data.get("L3 Cache")
        socket = socket_name(data.get("Socket"))
        bios = data.get("Since BIOS Version")
        note = None
    elif "Processor Model" in data:
        # BIOSTAR {"Socket": "AM5" / "1851", "Processor": "Ryzen 9" / "Intel Core i9 Processor", "Processor Model": "9950X" / "11900K",
        #          "Frequency", "GPU Frequency", "Core Name", "Watts", "Since BIOS Version": "X87AE916.BST"}
        series = re.sub(r'(?i)^(?:Intel|AMD)\b\s*|\s*\([^)]*\)|\s*\bProcessors?$', '', clean_text(data.get("Processor")) or '').strip()
        number = clean_text(data.get("Processor Model")) or ''
        family = re.search(r'(?i)\b(?:Core (i[3579])|Core (Ultra [3579]))$', series)
        if family and re.match(r'\d', number):
            number = f"{family.group(1) or family.group(2)}-{number}"  # "i9-11900K", "Ultra 9-285K", as in the other lists
        apu = re.fullmatch(r'(?i)(?:Bristol )?(A\d{1,2})', series)
        if apu:
            # "Bristol A12" + "9800E" -> "A12-9800E"; "A8" + "7600" -> "A8-7600", a bare 7600 is the Ryzen 5
            series = number = f"{apu.group(1)}-{number}"
        cores, l2, l3, note = None, None, None, None
        frequency, tdp = data.get("Frequency"), data.get("Watts")
        socket = socket_name(data.get("Socket"))
        bios = data.get("Since BIOS Version")
    elif "Part Number" in data:
        # EVGA {"Part Number": "Core i9 10900KF" / "Ryzen 9 5950X" / "Xeon E5-1620 V3" / "G4400T", "Core Count": "10 Cores + HT",
        #       "Frequency": "3.70 GHz", "PCI-E Lanes": "16", "BIOS": "1.19**", "notice": "Comet Lake-S"}
        text = re.sub(r'\bXEON\b', 'Xeon', clean_text(data.get("Part Number")) or '')
        name = re.fullmatch(r'(Core i[3579]|Ryzen [3579]|Xeon|Pentium|Celeron)[ -](.+)', text)
        series, number = name.groups() if name else (None, text)
        if series and series.startswith('Core i'):
            number = f"{series[5:]}-{number}"  # "i9-10900KF", as in the other lists
        # "8+16 Cores (32 Threads)": performance and efficient ones
        count = re.match(r'(\d+)(?:\+(\d+))? Cores', clean_text(data.get("Core Count")) or '')
        cores = int(count.group(1)) + int(count.group(2) or 0) if count else None
        frequency, tdp = re.sub(r'\s*P-Core$', '', clean_text(data.get("Frequency")) or ''), None
        l2, l3, socket, note = None, None, None, None
        bios = (clean_text(data.get("BIOS")) or '').rstrip('*')  # the asterisks refer to notes under the table
    else:
        series = data.get("Processor")
        number = data.get("CPU No.") or data.get("CPU No")
        number = re.sub(r'^U([3579])-', r'Ultra \1-', clean_text(number) or '')  # MSI "U7-270K Plus"
        cores = data.get("Core")
        frequency, tdp = data.get("Frequency") or data.get("CPU Speed"), data.get("Wattage")
        l2, l3 = data.get("L2"), data.get("L3")
        socket = socket_name(data.get("Socket"))
        bios = data.get("Validated since BIOS") or re.sub(r'(?i)\.zip$', '', str(data.get("Result") or ''))
        note = data.get("Note")

    number_clean, stepping = clean_cpu_number(number)
    if not number_clean:
        return None
    series_clean = clean_text(series)
    stepping = clean_text(data.get("Stepping") or data.get("CPU Rev.")) or stepping

    socket = socket or board_socket
    brand = brand_name(category, series_clean, number_clean, socket)
    model = cpu_model(series_clean, number_clean)
    if not model:
        return None
    entity = {
        "key": f"{(brand or '').upper()}|{model.upper()}",
        "brand": brand,
        "series": series_clean,
        "model": model,
        "name": cpu_display_name(series_clean, number_clean),
        "socket": socket,
        "cores": int_or_none(cores),
        "frequency": clean_text(frequency),
        "tdp": clean_text(tdp),
        "l2": clean_text(l2),
        "l3": clean_text(l3),
    }
    link = {"stepping": stepping, "bios": clean_text(bios), "note": clean_text(note)}
    return entity, link


def clean_cpu_number(number):
    """"i9-13900(B0)*" -> ("i9-13900", "B0"); "PRO 8300GE(100-000001189)" -> ("PRO 8300GE", None)."""
    text = clean_text(number)
    if not text:
        return None, None
    stepping = None
    for inner in re.findall(r'\(([^()]*)\)', text):
        if re.fullmatch(r'[A-Z]-?\d', inner.strip(), re.I):
            stepping = inner.strip().upper()
    text = re.sub(r'\([^()]*\)', ' ', text)
    text = re.sub(r'\s+', ' ', text.replace('*', '')).strip()
    return text, stepping


def cpu_model(series, number):
    """The model code that is the same in every list: "13900K", "285K", "PRO 8700G", "E3-1240 V3", "W-2295", "X2 240"."""
    text = re.sub(r'^(INTEL|AMD)\s+', '', number.upper())
    text = re.sub(r'\bW(\d{4})', r'W-\1', text)          # "Xeon W1250P" = "W-1250P"
    text = re.sub(r'-(V\d)\b', r' \1', text)              # "E5-2620-V3" = "E5-2620 V3"
    text = re.sub(r'\s+DUAL EDITION$', '', text)           # "9950X3D2 Dual Edition" = "9950X3D2"
    tokens = text.split()
    if not tokens:
        return None
    # "E3-1240 V3": the version belongs to the model
    if len(tokens) > 1 and re.fullmatch(r'V\d', tokens[-1]):
        tokens[-2:] = [tokens[-2] + ' ' + tokens[-1]]
    # the model number is the last token with a digit; words after it belong to it ("270K PLUS", "9950X3D2 DUAL EDITION")
    index = max([i for i, token in enumerate(tokens) if re.search(r'\d', token)] or [len(tokens) - 1])
    # "i9-13900K" -> "13900K", "Ultra 9-285K" -> "285K" (the series part is not in every list)
    number_token = re.sub(r'^(I[3579]|U[3579]|(ULTRA)?\d)-', '', tokens[index])
    prefix_stripped = number_token != tokens[index]
    code = ' '.join([number_token] + tokens[index + 1:])
    # a short bare number ("Athlon II X2 240", "Sempron 140") is only unique with the word before it,
    # unless that word is part of the series name every list has ("Core Ultra 5 225", "Core i7 920")
    if re.fullmatch(r'\d{1,3}', code) and index > 0 and not prefix_stripped:
        previous = tokens[index - 1]
        if previous not in ('CORE', 'ULTRA', 'PRO') and not re.fullmatch(r'I?\d', previous):
            code = previous + ' ' + code
    words = set(tokens) | set((series or '').upper().split())
    if 'PRO' in words and not code.startswith('PRO ') and not re.search(r'WX$', code):
        code = 'PRO ' + code
    return code


def cpu_display_name(series, number):
    """"Core i9" + "i9-13900K" -> "Core i9-13900K"; "Core Ultra 9" + "Ultra 9-285K" -> "Core Ultra 9-285K";
    "Ryzen 5" + "Ryzen 5 7500X3D" -> "Ryzen 5 7500X3D"; "Ryzen 3 PRO" + "PRO 8300GE" -> "Ryzen 3 PRO 8300GE"."""
    if not series:
        return number
    words = series.split()
    upper = number.upper()
    for n in range(len(words), 0, -1):
        prefix = ' '.join(words[-n:]).upper()
        if upper == prefix or upper.startswith(prefix + '-') or upper.startswith(prefix + ' '):
            return ' '.join(words[:-n] + [number])
    return series + ' ' + number


def brand_name(category, series, number, socket=None):
    if category in ('Intel', 'AMD'):
        return category
    # ASRock boards have no platform category; the socket tells it
    socket = (socket or '').upper()
    if socket.startswith('LGA'):
        return 'Intel'
    if re.match(r'^(AM\d|FM\d|STR|SP\d|SWRX|TR|S?TRX)', socket):
        return 'AMD'
    text = f"{series or ''} {number}".upper()
    if re.search(r'RYZEN|EPYC|ATHLON|THREADRIPPER|PHENOM|SEMPRON|OPTERON|\bFX\b', text):
        return 'AMD'
    if re.search(r'CORE|XEON|PENTIUM|CELERON|ATOM|ULTRA', text):
        return 'Intel'
    return category


def socket_name(socket):
    """One spelling per socket: "1700" -> LGA1700, "AMD Socket AM4" -> AM4, "sTRX4" -> STRX4."""
    socket = (clean_text(socket) or '').replace('*', '').strip()
    if not socket:
        return None
    if re.fullmatch(r'\d{4}|775', socket):
        return 'LGA' + socket
    # "LGA2011-3" is LGA2011-v3, not the older LGA2011
    socket = re.sub(r'2011\s*-\s*3\b', '2011-v3', socket)
    known = utils.utils.search_known_socket(socket)
    if known is None:
        name = re.sub(r'^(?:(?:AMD|Intel)\s+)?Socket\s+', '', socket, flags=re.I)
        if ' ' in name:
            return socket  # a description ("Intel CPU onboard"), not a socket name
        known = name.upper()
    socket = known
    # "TR5" and "sTR5" are the same socket
    return SOCKET_ALIASES.get(socket, socket)


SOCKET_ALIASES = {'TR5': 'STR5', 'WRX8': 'SWRX8', 'TRX4': 'STRX4'}


# ---------- memory ----------

def memory_from_row(data, board_memory_type):
    """(entity, link) from one memory support row, or None. Handles:
    ASUS    {"Vendors", "Part No.", "Size", "XMP/EXPO", "RAM Speed", "Run Speed", "SS/DS", "Chip Brand", "Timing", "Voltage", "DIMM", "Remark"}
    ASRock  {"Type": "DDR5", "": <vendor>, "RAM Speed", "Supported Speed", "Size", "Module": <part>, "Chip", "SS/DS",
             "XMP": "v", "EXPO": "v", "DIMM Socket Support", "OC", "BIOS": <voltage>, "Note", "notice": <list title>}"""
    if "DDR" in data and "Model" in data:
        # MSI  {"Vendor", "Model", "DDR": "DDR5", "SPD Speed (MT/s)", "Supported Speed (MT/s)", "Chipset": <chip>,
        #       "Voltage (V)", "Sided": "SINGLE", "Size (GB)": 24, "1|2|4 DIMM": "<span>&radic;</span> | ...", "notice"}
        vendor, part = data.get("Vendor"), data.get("Model")
        size = data.get("Size (GB)")
        sided = (clean_text(data.get("Sided")) or '').upper()
        entity_data = {"size": f"{size}GB" if str(size or '').strip().isdigit() else size, "type": data.get("DDR"),
                       "speed": data.get("SPD Speed (MT/s)"), "ss_ds": {"SINGLE": "SS", "DOUBLE": "DS"}.get(sided, sided),
                       "chip": data.get("Chipset"), "timing": None, "voltage": data.get("Voltage (V)"), "xmp_expo": None}
        link = {"run_speed": data.get("Supported Speed (MT/s)"), "dimm": msi_dimm_support(data), "note": data.get("notice")}
    elif "TimeSeries" in data:
        # GALAX {"Brand": "影驰 (GALAX)", "Model": "DDR5", "Name": "星耀 黑", "PartNumber": "BMS5BRL4BHF6800W32HG322C" / "CM4X8GD4000Z18K2-CN 1.35V",
        #        "Speed": "6800MHz", "Particle": "SK Hynix" / "/", "TimeSeries": "CL18-22-22-42" / "默频：CL40-39-39-77 XMP/EXPO：CL32-39-39-90",
        #        "Capacity": "16GB×2" / "16G*2" / "16GX1"}
        vendor = list_vendor(data.get("Brand"))
        part = re.sub(r'\s+-', '-', clean_text(data.get("PartNumber")) or '')
        voltage = re.search(r'\s+(1\.\d+)V$', part)
        part = colorful_part_number(re.sub(r'\s+\d\.\d+V$', '', part), vendor)
        part = re.sub(r'^BAO(?=\dG)', 'BA0', part)  # COLORFUL "BAO8G3200D4TP16"
        if vendor != 'GALAX' and re.search(r'[\u4e00-\u9fff]', part):
            return None  # a description ("金士顿DDR4 3200MHz CL22 8G普条"), not a part number
        capacity = re.match(r'(?i)(\d+)\s*GB?\s*(?:[*×X]\s*(\d))?$', clean_text(data.get("Capacity")) or '')
        modules = capacity.group(2) if capacity and capacity.group(2) not in (None, '1') else None
        speed = re.search(r'\d{4,5}', data.get("Speed") or '')
        timing = re.search(r'\d+(?:-\d+)*', re.split('[:：]', data.get("TimeSeries") or '')[-1])  # the last one is of the profile
        chip = clean_text(data.get("Particle"))
        entity_data = {"size": f"{modules + 'x' if modules else ''}{capacity.group(1)}GB" if capacity else data.get("Capacity"),
                       "type": data.get("Model"), "speed": speed.group(0) if speed else None, "ss_ds": None,
                       "chip": None if chip in ('/', 'N/A') else chip, "timing": timing.group(0) if timing else None,
                       "voltage": voltage.group(1) + 'V' if voltage else None, "xmp_expo": None}
        link = {"run_speed": None, "dimm": None, "note": None}
    elif "Memory socket support" in data:
        # COLORFUL {"CPU Series": "Ryzen 9000 Series CPU", "Speed": "5600原生", "Module Supplier": "G.SKILL (芝奇)", "Capacity": "24GB*2" / "16G",
        #           "Ranks x DRAM devices": "1R*8", "Module P/N.", "SS/DS", "Chip Brand", "Timing", "Voltage": "1.40",
        #           "Memory socket support": "1，2" / "1.2" / "V", "XMP": "V" / "N/A", "Native": "4800", "RGB"}
        vendor = list_vendor(data.get("Module Supplier"))
        part = colorful_part_number(data.get("Module P/N."), vendor)
        # "16", "8*4" and "64C" are typing errors for "16G", "8G*4" and "64G"
        capacity = re.match(r'(?i)(\d+)\s*[GC]?B?(?:\s*\*\s*(\d))?$', clean_text(data.get("Capacity")) or '')
        modules = capacity.group(2) if capacity and capacity.group(2) not in (None, '1') else None
        size = f"{modules + 'x' if modules else ''}{capacity.group(1)}GB" if capacity else data.get("Capacity")
        speed = re.search(r'\d{4,5}', clean_text(data.get("Speed")) or '')  # also "X6400 E6000", "10200（8000 CPU）"
        run_speed = re.search(r'\d{4,5}', clean_text(data.get("Run Speed")) or '')
        voltage = re.sub(r'^([\d.]+)v?$', r'\1V', clean_text(data.get("Voltage")) or '', flags=re.I)
        entity_data = {"size": size, "type": None, "speed": speed.group(0) if speed else None, "ss_ds": data.get("SS/DS"),
                       "chip": data.get("Chip Brand"), "timing": data.get("Timing"), "voltage": voltage,
                       "xmp_expo": "XMP" if clean_text(data.get("XMP")) == "V" else None}
        link = {"run_speed": run_speed.group(0) if run_speed else None,
                "dimm": ','.join(sorted(set(re.findall(r'[1248]', data.get("Memory socket support") or '')))),
                "note": data.get("CPU Series")}
    elif "Module Supplier" in data and "Module P/N." in data:
        # GIGABYTE {"Speed": "9200", "Module Supplier", "Capacity"/"Density": "24GB", "Rank", "Module P/N.", "SS/DS",
        #           "Chip Brand", "Timing", "Voltage", "XMP": "v", "EXPO": "", "Native": "6400", "DIMM": "1,2", "notice": <CPU series>}
        vendor, part = data.get("Module Supplier"), data.get("Module P/N.")
        xmp = '/'.join(name for name in ('XMP', 'EXPO') if clean_text(data.get(name)))
        entity_data = {"size": data.get("Capacity") or data.get("Density"), "type": data.get("Type"), "speed": data.get("Speed"),
                       "ss_ds": data.get("SS/DS"), "chip": data.get("Chip Brand"), "timing": data.get("Timing"),
                       "voltage": data.get("Voltage"), "xmp_expo": xmp}
        link = {"run_speed": None, "dimm": data.get("DIMM"), "note": data.get("notice")}
    elif "Part NO." in data:
        # BIOSTAR {"Brand", "Part NO.", "Size": "16G", "XMP/EXPO Support": "XMP" / "N/A", "Type": "DDR5 5200",
        #          "Support Frequency": "5200", "SS/DS", "DIMM": "1,2"}; older lists have only the brand, part, size and type
        vendor, part = data.get("Brand"), data.get("Part NO.")
        type_speed = re.match(r'(?i)\s*(DDR\d)\D*(\d{3,5})?', clean_text(data.get("Type")) or '')
        xmp = clean_text(data.get("XMP/EXPO Support")) or ''
        entity_data = {"size": re.sub(r'(?i)(\d)\s*G$', r'\1GB', clean_text(data.get("Size")) or ''),
                       "type": type_speed.group(1).upper() if type_speed else None,
                       "speed": type_speed.group(2) if type_speed else None, "ss_ds": data.get("SS/DS"), "chip": None,
                       "timing": None, "voltage": None, "xmp_expo": xmp if re.search(r'XMP|EXPO', xmp, re.I) else None}
        link = {"run_speed": data.get("Support Frequency"), "dimm": data.get("DIMM"), "note": None}
    elif "DIMM Size (Gb)" in data:
        # EVGA {"Vendor", "Part Number": "*CMK64GX4M2D3000C16", "DIMM Size (Gb)": "32G" / "8", "Total Size (Gb)": "64G",
        #       "Frequency": "3000 MHz", "Timing", "Voltage", "DIMM": "1+2", "BIOS", "CPU": "SKX"}
        vendor, part = data.get("Vendor"), (clean_text(data.get("Part Number")) or '').lstrip('*')
        speed = re.match(r'\d+', clean_text(data.get("Frequency")) or '')
        voltage = clean_text(data.get("Voltage"))
        entity_data = {"size": re.sub(r'(?i)^(\d+)\s*G?B?$', r'\1GB', clean_text(data.get("DIMM Size (Gb)")) or ''),
                       "type": board_memory_type or evga_memory_type(speed, voltage), "speed": speed.group(0) if speed else None, "ss_ds": None, "chip": None,
                       "timing": data.get("Timing"), "voltage": voltage, "xmp_expo": None}
        link = {"run_speed": None, "dimm": evga_dimm_count(data),
                "note": ' '.join(filter(None, [clean_text(data.get("notice")), clean_text(data.get("CPU"))]))}
    elif "Module" in data or ("Part No." not in data and "" in data):
        vendor, part = data.get(""), data.get("Module")
        xmp = '/'.join(name for name in ('XMP', 'EXPO') if clean_text(data.get(name)))
        voltage = data.get("BIOS") if re.fullmatch(r'\d\.\d+', clean_text(data.get("BIOS")) or '') else None
        entity_data = {"size": data.get("Size"), "type": data.get("Type"), "speed": data.get("RAM Speed"),
                       "ss_ds": data.get("SS/DS"), "chip": data.get("Chip"), "timing": None, "voltage": voltage, "xmp_expo": xmp}
        link = {"run_speed": data.get("Supported Speed"), "dimm": data.get("DIMM Socket Support"),
                "note": ' '.join(filter(None, [clean_text(data.get("notice")), clean_text(data.get("Note"))]))}
    else:
        vendor, part = data.get("Vendors"), data.get("Part No.")
        entity_data = {"size": data.get("Size"), "type": None, "speed": data.get("RAM Speed"), "ss_ds": data.get("SS/DS"),
                       "chip": data.get("Chip Brand"), "timing": data.get("Timing"), "voltage": data.get("Voltage"),
                       "xmp_expo": data.get("XMP/EXPO")}
        link = {"run_speed": data.get("Run Speed"), "dimm": data.get("DIMM"), "note": data.get("Remark")}

    vendor, part = clean_text(vendor), clean_text(part)
    if not vendor or not part:
        return None
    size = memory_size(entity_data["size"])
    entity = {key: clean_text(value) for key, value in entity_data.items()}
    entity.update({
        "key": f"{vendor.upper()}|{part.upper()}|{(size or '').upper()}",
        "vendor": vendor,
        "part_number": part,
        "size": size,
        "type": clean_text(entity_data["type"]) or board_memory_type,
    })
    entity.update(memory_size_parts(size))
    link = {key: clean_text(value) or None for key, value in link.items()}
    return entity, link


def msi_dimm_support(data):
    """MSI {"1|2|4 DIMM": "<span>&radic;</span> | <span>&radic;</span> | <span></span>"} -> "1,2"."""
    for header, value in data.items():
        if header.upper().endswith(' DIMM') and '|' in header:
            counts = [c.strip() for c in header[:-5].split('|')]
            marks = [clean_text(re.sub(r'<[^>]+>', ' ', html.unescape(part))) for part in str(value or '').split('|')]
            return ','.join(c for c, mark in zip(counts, marks) if mark) or None
    return None


# COLORFUL and GALAX lists: product lines, Chinese names and typing errors of a vendor -> the name the other lists have; the first match wins
LIST_VENDORS = [
    (r'七彩虹|^C[LO]+R?F|^IGAM|^CVN|^BATTLE-?AX', 'COLORFUL'),
    (r'^XPG|^A-DATA|^WG\b|威刚', 'ADATA'),
    (r'^TT\b', 'Thermaltake'),
    (r'^ORIGIN', 'Origin Code'),
    (r'^KINGSTON|^HY$|金士顿', 'Kingston'),
    (r'金百达', 'KingBank'),
    (r'英睿达', 'Crucial'),
    (r'^GLOW|光威', 'GLOWAY'),
    (r'储奇', 'CHUQI'),
    (r'影驰', 'GALAX'),
    (r'芝奇', 'G.SKILL'),
    (r'海盗船|^CORSAIR', 'CORSAIR'),
    (r'^ASAGRD', 'Asgard'),
    (r'^GEI$', 'GEIL'),
    (r'^PREOATDR|掠夺者|PREDATOR', 'PREDATOR'),
    (r'宏碁', 'Acer'),
    (r'十铨', 'TEAM'),
    (r'金泰克', 'Kimtigo'),
    (r'佰维', 'BIWIN'),
    (r'雷克沙', 'Lexar'),
    (r'科赋', 'KLEVV'),
    (r'金邦|千禧', 'GEIL'),
    (r'阿斯[加嘉]特', 'Asgard'),
    (r'新乐士', 'SAMNIX'),
    (r'玖合', 'JUHOR'),
    (r'联想', 'Lenovo'),
    (r'紫光云彣', 'UniWhen'),
]


def list_vendor(vendor):
    """"iGame（影系列）" -> "COLORFUL", "TEAM-711" -> "TEAM"."""
    vendor = clean_text(vendor) or ''
    for pattern, name in LIST_VENDORS:
        if re.search(pattern, vendor, re.I):
            return name
    return re.sub(r'\s*[(（].*$|-\d{3}$', '', vendor)


def colorful_part_number(part, vendor):
    """"BA16G5200D5TP40R-K81C03（标签） BA16G5200D5TP40R（CPU-Z）" (on the label, in CPU-Z) -> "BA16G5200D5TP40R":
    COLORFUL's own labels add the chip and latency code to the part number."""
    part = re.split(r'\s*[(（]+\s*(?:标签|label|外观)', clean_text(part) or '', flags=re.I)[0]
    if vendor == 'COLORFUL':
        part = re.sub(r'\s*[\s-]\s*[A-Z][A-Z0-9]{1,2}C\d{2}$', '', part)
    return part


def evga_memory_type(speed, voltage):
    """Only for boards whose type is not known (LGA1151 had DDR3 and DDR4 boards); the lists do not name it. DDR3 ends below 3200 and needs at least 1.5V from 2133 up; otherwise the board's type is used."""
    speed = int(speed.group(0)) if speed else 0
    volts = re.match(r'\d+(?:\.\d+)?', voltage or '')
    if speed >= 3200 or (speed >= 2133 and volts and float(volts.group(0)) < 1.5):
        return 'DDR4'
    return None


def evga_dimm_count(data):
    """How many modules were tested. "DIMM" names the slots ("2+4", "1~4", "1-8"), the sizes give the count too;
    None when the two disagree. An asterisk at the part number: tested with both 2 and 4 modules."""
    if (clean_text(data.get("Part Number")) or '').startswith('*'):
        return '2,4'
    slots = clean_text(data.get("DIMM")) or ''
    ends = re.fullmatch(r'(\d+)\s*[-~]\s*(\d+)', slots)
    count = int(ends.group(2)) - int(ends.group(1)) + 1 if ends else len(re.findall(r'\d+', slots))
    size, total = (re.match(r'\d+', clean_text(data.get(column)) or '') for column in ("DIMM Size (Gb)", "Total Size (Gb)"))
    if not count or not size or not total or int(size.group(0)) * count != int(total.group(0)):
        return None
    return str(count)


def memory_size_parts(size):
    """"2x16GB" -> 2 modules of 16 GB, 32 GB; "16GB" -> 1, 16, 16; anything else -> empty."""
    m = re.fullmatch(r'(?:(\d+)x)?(\d+)GB', size or '', re.I)
    if not m:
        return {"modules": None, "module_gb": None, "total_gb": None}
    modules, module_gb = int(m.group(1) or 1), int(m.group(2))
    return {"modules": modules, "module_gb": module_gb, "total_gb": modules * module_gb}


def memory_size(size):
    """"2x 16GB" -> "2x16GB", "16 GB" -> "16GB"."""
    size = clean_text(size)
    if not size:
        return None
    size = re.sub(r'\s+', '', size)
    return re.sub(r'(?i)(\d)\s*[x*]\s*(\d)', r'\1x\2', size)


# ---------- storage ----------

def storage_from_row(data):
    """Entity from one device support row, or None. Handles:
    ASUS    {"Device Type": "M.2 SSD", "Type", "Vendor", "Model", "Interface/mode"}
    ASRock  {"Vender", "Size", "Interface", "Length", "Part No."}"""
    if "PCI-E Architecture" in data or "M.2 Size" in data:
        # MSI {"Type": "M.2", "Vendor", "Model", "M.2 Size": "2280", "PCI-E Architecture": "Gen4", "Capacity": "1TB"}
        vendor, model = data.get("Vendor"), data.get("Model")
        size = clean_text(data.get("Capacity"))
        generation = clean_text(data.get("PCI-E Architecture"))
        interface = f"PCIe {generation}" if generation and generation.upper().startswith('GEN') else generation
        kind = clean_text(data.get("Type"))
        type = "M.2 SSD" if kind and kind.upper().startswith('M.2') else storage_type(kind)
    elif "Devices Type" in data:
        # GIGABYTE {"Devices Type": "M.2 SSD", "Module Supplier", "Interface": "PCIe NVMe", "PCIe Gen": "Gen4x4",
        #           "Form Factor": "M.2 2280", "Model \\ Module P/N.", "Capacity": "1TB"}
        vendor = data.get("Module Supplier")
        model = next((value for key, value in data.items() if key.startswith("Model")), None)
        generation = clean_text(data.get("PCIe Gen"))
        interface = f"PCIe {generation}" if generation and generation.upper().startswith('GEN') else clean_text(data.get("Interface"))
        size = clean_text(data.get("Capacity"))
        type = storage_type(data.get("Devices Type"))
    elif "Brand" in data:
        # BIOSTAR {"Brand": "WD", "Model": "Blue SN5000", "Size": "4TB", "Interface": "PCIe NVMe", "Length": "2280", "Note"}
        vendor, model = data.get("Brand"), clean_text(data.get("Model"))
        # older lists: {"Brand", "Model", "Size", "Type": "SATA", "notice": "M.2 SSD"}
        interface, size = clean_text(data.get("Interface") or data.get("Type")), clean_text(data.get("Size"))
        # a series name, the same for every capacity
        if model and size and size.upper() not in model.upper():
            model = f"{model} {size}"
        if data.get("notice") or re.search(r'\d{4}', clean_text(data.get("Length")) or '') or 'NVME' in (interface or '').upper():
            type = "M.2 SSD"
        else:
            type = "SATA SSD" if 'SATA' in (interface or '').upper() else None
    elif "Vender" in data:
        vendor, model = data.get("Vender"), data.get("Part No.")
        interface, size = clean_text(data.get("Interface")), clean_text(data.get("Size"))
        if clean_text(data.get("Length")):
            type = "M.2 SSD"
        elif interface and 'SATA' in interface.upper():
            type = "SATA SSD"
        else:
            type = None
    else:
        vendor, model = data.get("Vendor"), data.get("Model")
        interface, size = clean_text(data.get("Interface/mode")), None
        type = storage_type(data.get("Device Type"))
        if (clean_text(data.get("Device Type")) or '').lower() in NOT_STORAGE_TYPES:
            return None
    vendor, model = clean_text(vendor), clean_text(model)
    # ASRock once had two lists with the values moved: the length (2280) as the vendor
    if not vendor or not model or re.fullmatch(r'22\d{2,3}', vendor):
        return None
    return {"key": f"{vendor.upper()}|{model.upper()}", "vendor": vendor, "model": model,
            "type": type, "interface": interface, "size": size}


def storage_type(device_type):
    """"M.2 SSD(M Key)" -> "M.2 SSD", "HDD Devices" -> "HDD", "SSD Devices" -> "SSD"."""
    text = clean_text(device_type)
    if not text:
        return None
    text = re.sub(r'\s*\([^)]*\)\s*', '', text)
    return re.sub(r'\s+Devices$', '', text)


# ---------- board data ----------

def first_value_by_board(db, techspec_type):
    values = {}
    for row in db.cursor.execute('SELECT mb_item_id, text FROM motherboard_techspecs WHERE type = ? ORDER BY id', (techspec_type,)):
        values.setdefault(row['mb_item_id'], row['text'])
    return values


def memory_types_by_board(db):
    """DDR3/DDR4/DDR5 from the board's memory techspec; boards that name several types get none."""
    found = {}
    for row in db.cursor.execute("SELECT mb_item_id, text FROM motherboard_techspecs WHERE type = 'memory'"):
        for ddr in re.findall(r'\bDDR\s?([345])\b', row['text'] or '', re.I):
            found.setdefault(row['mb_item_id'], set()).add('DDR' + ddr)
    return {mb_item_id: types.pop() for mb_item_id, types in found.items() if len(types) == 1}


def boards_with_memory_techspec(db):
    return {row['mb_item_id'] for row in db.cursor.execute("SELECT DISTINCT mb_item_id FROM motherboard_techspecs WHERE type = 'memory'")}


# ---------- saving ----------

def merge(entities, entity):
    """The first row of a part gives its fields; later rows only fill the ones still empty."""
    stored = entities.get(entity['key'])
    if stored is None:
        entities[entity['key']] = entity
        return
    for field, value in entity.items():
        if stored.get(field) in (None, '') and value not in (None, ''):
            stored[field] = value


def merge_link(links, key, link):
    """A board can list the same part more than once (two steppings, two DIMM configurations):
    the distinct values are kept, "B0, C0"; DIMM counts are joined as a set, "1,2,4"."""
    stored = links.get(key)
    if stored is None:
        links[key] = dict(link)
        return
    for field, value in link.items():
        if value in (None, ''):
            continue
        if field == 'dimm':
            counts = set(re.split(r'\s*,\s*', stored.get(field) or '')) | set(re.split(r'\s*,\s*', value))
            counts.discard('')
            stored[field] = ','.join(sorted(counts, key=lambda c: (not c.isdigit(), int(c) if c.isdigit() else 0, c)))
            continue
        values = [v for v in (stored.get(field) or '').split(', ') if v]
        if value not in values:
            stored[field] = ', '.join(values + [value])


def save_entities(db, table, fields, entities):
    """Upsert by key; updated_at changes only when a field did. Returns {key: id}."""
    columns = ', '.join(['key'] + fields)
    placeholders = ', '.join(['?'] * (len(fields) + 1))
    updates = ', '.join(f'{field} = excluded.{field}' for field in fields)
    changed = ' OR '.join(f'{table}.{field} IS NOT excluded.{field}' for field in fields)
    db.cursor.executemany(
        f'INSERT INTO {table} ({columns}) VALUES ({placeholders}) '
        f'ON CONFLICT(key) DO UPDATE SET {updates}, updated_at = CURRENT_TIMESTAMP WHERE {changed}',
        [[entity['key']] + [entity.get(field) for field in fields] for entity in entities.values()])
    return {row['key']: row['id'] for row in db.cursor.execute(f'SELECT id, key FROM {table}')}


def save_links(db, table, id_column, fields, links, ids):
    db.cursor.execute(f'DELETE FROM {table}')
    columns = ', '.join(['mb_item_id', id_column] + fields)
    placeholders = ', '.join(['?'] * (len(fields) + 2))
    db.cursor.executemany(
        f'INSERT INTO {table} ({columns}) VALUES ({placeholders})',
        [[mb_item_id, ids[key]] + [link.get(field) for field in fields] for (mb_item_id, key), link in links.items()])


def delete_unlinked(db, table, link_table, id_column):
    db.cursor.execute(f'DELETE FROM {table} WHERE id NOT IN (SELECT {id_column} FROM {link_table})')
    return db.cursor.rowcount


# ---------- helpers ----------

def clean_text(value):
    if value is None:
        return None
    text = re.sub(r'[™®©]', '', str(value))
    text = re.sub(r'\s+', ' ', text).strip()
    return text or None


def int_or_none(value):
    text = clean_text(value)
    return int(text) if text and re.fullmatch(r'\d{1,3}', text) else None


# ---------- motherboards ----------

MOTHERBOARD_FIELDS = ["manufacturer", "platform", "name", "model", "socket", "chipset", "form_factor",
                      "memory_type", "memory_slots", "max_memory_gb", "image", "link", "price"]

# most specific first: "Micro ATX" and "E-ATX" also contain "ATX"
FORM_FACTORS = [
    (r'SSI[\s-]*EEB|\bEEB\b', 'EEB'),
    (r'SSI[\s-]*CEB|\bCEB\b', 'CEB'),
    (r'\bXL[\s-]*ATX', 'XL-ATX'),
    (r'\bE[\s-]*ATX|EXTENDED[\s-]*ATX', 'E-ATX'),
    (r'MICRO[\s-]*ATX|\bM[\s-]*ATX|\bU[\s-]*ATX', 'Micro ATX'),
    (r'THIN[\s-]*MINI[\s-]*ITX', 'Thin Mini-ITX'),
    (r'MINI[\s-]*ITX', 'Mini-ITX'),
    (r'MINI[\s-]*DTX', 'Mini-DTX'),
    (r'\bATX', 'ATX'),
    (r'(?<![\w-])ITX\b', 'Mini-ITX'),  # COLORFUL "170 x 180mm ITX"
]
# board sizes in cm (either order) when the text only gives the size
FORM_FACTOR_SIZES = [((30.5, 24.4), 'ATX'), ((24.4, 24.4), 'Micro ATX'), ((17.0, 17.0), 'Mini-ITX'),
                     ((30.5, 26.7), 'E-ATX'), ((30.5, 27.7), 'E-ATX'), ((30.5, 33.0), 'EEB'), ((30.5, 25.9), 'CEB')]


# sockets whose boards all take one memory type (LGA1700 and older Intel sockets had DDR4 and DDR5 / DDR3 and DDR4 boards)
SOCKET_MEMORY_TYPES = {'AM4': 'DDR4', 'AM5': 'DDR5', 'LGA1851': 'DDR5', 'STR5': 'DDR5', 'SWRX8': 'DDR4', 'STRX4': 'DDR4',
                       'TR4': 'DDR4', 'LGA1150': 'DDR3', 'LGA4677': 'DDR5', 'LGA2066': 'DDR4', 'LGA2011-V3': 'DDR4', 'LGA1200': 'DDR4',
                       'LGA3647': 'DDR4'}


def build_motherboards(db):
    """One row per motherboard_items row, with the fields parsed out of its techspecs. Upsert by id."""
    specs = {}
    for row in db.cursor.execute(
            "SELECT mb_item_id, type, text FROM motherboard_techspecs "
            "WHERE type IN ('cpu_socket', 'cpu', 'chipset', 'form_factor', 'memory', 'name', 'model', 'image') ORDER BY id"):
        specs.setdefault(row['mb_item_id'], {}).setdefault(row['type'], []).append(row['text'] or '')
    overviews = {}
    for row in db.cursor.execute("SELECT mb_item_id, type, text FROM motherboard_overviews "
                                 "WHERE type IN ('name', 'model', 'image') ORDER BY id"):
        overviews.setdefault(row['mb_item_id'], {}).setdefault(row['type'], []).append(row['text'] or '')

    listed_memory_types = memory_types_by_list(db)
    listed_sockets = sockets_by_list(db)
    boards = []
    for item in db.cursor.execute('SELECT id, title, link, price, category, manufacturer FROM motherboard_items ORDER BY id').fetchall():
        spec, overview = specs.get(item['id'], {}), overviews.get(item['id'], {})
        memory = spec.get('memory', [])
        chipset = chipset_name(spec.get('chipset', [])) or chipset_name([item['title'] or ''])
        # the techspec row, else the CPU text, else the chipset (boards whose manufacturer run never derived it),
        # else the socket of the CPUs in its list
        socket = socket_name(first(spec.get('cpu_socket'))) \
            or next(filter(None, (utils.utils.search_known_socket(text) for text in spec.get('cpu', []))), None) \
            or (utils.utils.search_socket_by_chipset(chipset) if chipset else None) \
            or listed_sockets.get(item['id'])
        socket = SOCKET_ALIASES.get(socket, socket)
        boards.append({
            "id": item['id'],
            "manufacturer": item['manufacturer'],
            "platform": item['category'] if item['category'] in ('Intel', 'AMD') else brand_name(None, chipset or '', '', socket),
            "name": clean_text(first(spec.get('name')) or first(overview.get('name')) or item['title']),
            "model": clean_text(first(spec.get('model')) or first(overview.get('model'))),
            "socket": socket,
            "chipset": chipset,
            "form_factor": form_factor_name(spec.get('form_factor', [])),
            "memory_type": memory_type_name(memory) or SOCKET_MEMORY_TYPES.get(socket) or listed_memory_types.get(item['id']),
            "memory_slots": memory_slots(memory),
            "max_memory_gb": max_memory_gb(memory),
            "image": full_image_url(first(spec.get('image')) or first(overview.get('image'))),
            "link": item['link'],
            "price": item['price'] if isinstance(item['price'], (int, float)) else None,
        })

    columns = ', '.join(['id'] + MOTHERBOARD_FIELDS)
    placeholders = ', '.join(['?'] * (len(MOTHERBOARD_FIELDS) + 1))
    updates = ', '.join(f'{field} = excluded.{field}' for field in MOTHERBOARD_FIELDS)
    changed = ' OR '.join(f'motherboards.{field} IS NOT excluded.{field}' for field in MOTHERBOARD_FIELDS)
    db.cursor.executemany(
        f'INSERT INTO motherboards ({columns}) VALUES ({placeholders}) '
        f'ON CONFLICT(id) DO UPDATE SET {updates}, updated_at = CURRENT_TIMESTAMP WHERE {changed}',
        [[board['id']] + [board[field] for field in MOTHERBOARD_FIELDS] for board in boards])
    db.cursor.execute('DELETE FROM motherboards WHERE id NOT IN (SELECT id FROM motherboard_items)')
    return len(boards)


def sockets_by_list(db):
    """The socket of the board's supported CPUs (their links are saved before the boards); none when the list mixes sockets.
    FM2 and AM3 CPUs also fit FM2+ and AM3+ boards, so a list with both is of the "+" board."""
    sockets = {}
    for row in db.cursor.execute('SELECT DISTINCT l.mb_item_id, c.socket FROM motherboard_cpu l JOIN cpus c ON c.id = l.cpu_id '
                                 'WHERE c.socket IS NOT NULL'):
        sockets.setdefault(row['mb_item_id'], set()).add(row['socket'])
    result = {}
    for board, names in sockets.items():
        newest = max(names, key=len)
        if names <= {newest, newest.rstrip('+')}:
            result[board] = newest
    return result


def memory_types_by_list(db):
    """The type of the board's supported memories (their links are saved before the boards); none when the list mixes types."""
    return {row['mb_item_id']: row['type'] for row in db.cursor.execute(
        'SELECT l.mb_item_id, MIN(m.type) AS type FROM motherboard_memory l JOIN memories m ON m.id = l.memory_id '
        'WHERE m.type IS NOT NULL GROUP BY l.mb_item_id HAVING COUNT(DISTINCT m.type) = 1')}


def chipset_name(texts):
    """"Intel® Z790 Chipset" -> "Z790", "- AMD B650" -> "B650", "AMD TRX50" -> "TRX50", title "PRIME B760M-A" -> "B760"."""
    for text in texts:
        text = clean_text(text) or ''
        # "A620A", and title suffixes "B760M-", "B250I ", "H610T"
        m = re.search(r'\b(W?TRX\d{2}|WRX\d{2}|[ABHQZXWC]\d{2,3}[AE]?|H310(?=C\b))(?=[MIT]?\b|[MIT]?-|\s|(?<=H310)C\b)', text.upper(), re.A)
        if m:
            return m.group(1)
    return None


def form_factor_name(texts):
    text = ' '.join(clean_text(t) or '' for t in texts).upper()
    for pattern, name in FORM_FACTORS:
        if re.search(pattern, text):
            return name
    for a, b in re.findall(r'(\d+(?:\.\d+)?)\s*CM\s*X\s*(\d+(?:\.\d+)?)\s*CM', text):
        size = sorted([float(a), float(b)], reverse=True)
        for (x, y), name in FORM_FACTOR_SIZES:
            if abs(size[0] - max(x, y)) <= 0.3 and abs(size[1] - min(x, y)) <= 0.3:
                return name
        # shortened boards: the largest standard the size fits into
        if size[0] <= 17.3:
            return 'Mini-ITX'
        if size[0] <= 24.7:
            return 'Micro ATX'
        if size[0] <= 31.2 and size[1] <= 24.7:
            return 'ATX'
        if size[0] <= 31.2 and size[1] <= 27.9:
            return 'E-ATX'
    return None


def memory_type_name(texts):
    # also glued text: "DDR45000(OC)", "ChannelDDR42666", "2DDR3", "DDR3L"; not LPDDR
    types = sorted({'DDR' + d for text in texts
                    for d in re.findall(r'(?<!LP)DDR\s?([2345])(?=L\b|\b|\d{4})', text or '', re.I)})
    return '/'.join(types) or None


def memory_slots(texts):
    counts = [int(n) for text in texts for n in re.findall(r'(\d{1,2})\s*x\s*(?:\d(?:\.\d+)?V\s*)?(?:DDR\d\s*)?(?:(?:U-?|SO-?|R-?)?DIMM|memory\s+slots?)', text or '', re.I)]
    counts += [int(n) for text in texts for n in re.findall(r'Total\s+Slots\s*:\s*(\d{1,2})\b', text or '', re.I)]
    # MSI: "4x DDR5, Maximum Memory Capacity 256GB"
    counts += [int(n) for text in texts for n in re.findall(r'^\s*(\d{1,2})\s*x\s*DDR\d\s*(?:,|$)', text or '', re.I)]
    if counts:
        return max(counts)  # below: also matches notes such as "... when four DIMMs are installed"
    # COLORFUL: "4 DDR4 memory sockets are provided", "Four DDR5 memory sockets", "2*DDR4 SO-DIMM slots", "2 DIMM slots"
    counts += [int(n) if n.isdigit() else MEMORY_SLOT_WORDS[n.lower()] for text in texts for n in re.findall(
        r'(?<![\w.-])(?<!DDR )(\d{1,2}|one|two|four|eight)\s*[*×]?\s*(?:DDR\s?\d\s+)?(?:memory\s+(?:sockets|slots?)|(?:SO-?|U-?)?DIMMs?(?![a-z0-9_])(?!\s+per\b))', text or '', re.I)]
    # GALAX: "4*DDR5 支持XMP", "支持DDR5*4内存"
    counts += [int(a or b) for text in texts for a, b in re.findall(r'(?<![\w.-])(\d)\*DDR\d(?!\d)(?!\s*\w*DIMM)|DDR\d\*(\d)(?!\d|\s*G)', text or '', re.I)]
    return max(counts) if counts else None


MEMORY_SLOT_WORDS = {'one': 1, 'two': 2, 'four': 4, 'eight': 8}


def max_memory_gb(texts):
    sizes = []
    for text in texts:
        # "Max 64GB", "Maximum Memory Capacity 256GB" (MSI), "memory slots, support up to 128GB" (MSI),
        # "4 x DDR4 DIMM sockets supporting up to 128 GB", "Max. Capacity 256 GB" (GIGABYTE)
        for number, unit in re.findall(r'(?:max(?:imum)?\.?\s*(?:capacity of system memory\s*:?|memory size\s*:?|memory(?:\s+capacity)?\s*:?|capacity\s*(?:of|:)?|up to)?|support(?:s|ing)?\s+up\s+to)\s*(\d+(?:\.\d+)?)\s*(GB|TB)',
                                       text or '', re.I):
            sizes.append(float(number) * (1024 if unit.upper() == 'TB' else 1))
        # GALAX "2*DIMM可扩展至64GB", "最大支持64GB", "最大128GB"
        sizes += [float(number) for number in re.findall(r'(?:可扩展至|最大(?:支持)?)\s*(\d+)\s*GB', text or '', re.I)]
    return int(max(sizes)) if sizes else None


def first(values):
    for value in values or []:
        if value and value.strip():
            return value.strip()
    return None


def full_image_url(src):
    """ASUS image service thumbnails ("https://dlcdnwebimgs.asus.com/gain/<id>//w184") -> the full image ("https://dlcdnwebimgs.asus.com/gain/<id>/")."""
    if not src:
        return src
    m = re.match(r'^(https?://dlcdnwebimgs\.asus\.com/gain/[^/]+/)', src)
    return m.group(1) if m else src
