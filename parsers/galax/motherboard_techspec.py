import html
import re

from models.manufacturer import Manufacturer
from models.motherboard_techspec import MotherboardTechSpec
from parsers.galax.site import get_motherboard

TITLE_TYPES = {
    "芯片组": MotherboardTechSpec.TYPE_CHIPSET,
    "cpu插座": MotherboardTechSpec.TYPE_CPU_SOCKET,
    "cpu支持": MotherboardTechSpec.TYPE_CPU,
    "支持cpu": MotherboardTechSpec.TYPE_CPU,
    "内存规格": MotherboardTechSpec.TYPE_MEMORY,
    "内存支持": MotherboardTechSpec.TYPE_MEMORY,
    "扩展插槽": MotherboardTechSpec.TYPE_EXPANSION_SLOTS,
    "扩展槽": MotherboardTechSpec.TYPE_EXPANSION_SLOTS,
    "存储接口": MotherboardTechSpec.TYPE_STORAGE,
    "存储设备": MotherboardTechSpec.TYPE_STORAGE,
    "显示接口": MotherboardTechSpec.TYPE_GRAPHICS,
    "i/o接口": MotherboardTechSpec.TYPE_BACK_PANEL_PORTS,
    "usb": MotherboardTechSpec.TYPE_USB,
    "音频": MotherboardTechSpec.TYPE_AUDIO,
    "音频设备": MotherboardTechSpec.TYPE_AUDIO,
    "网络": MotherboardTechSpec.TYPE_LAN,
    "规格": MotherboardTechSpec.TYPE_FORM_FACTOR,  # "M-ATX(245*245mm)"
    "尺寸": MotherboardTechSpec.TYPE_FORM_FACTOR,
}
# the model row is sometimes copied from another board ("B660M-G V2" of the B660M-G V3 2.5G); the name of the product is right
SKIPPED_TITLES = {"型号", "型号名称", "品牌"}


def start_parser_motherboard_techspec(mbir):
    motherboard_techspecs = []
    for motherboard_item in mbir.getAllMotherboardsByManufacturer(Manufacturer().GALAX):
        board = get_motherboard(motherboard_item.orig_id)
        if board is None:
            continue
        rows = parse_board(board)
        if not board.get("SpecGroups"):
            print("Error: galax motherboard without specs:", motherboard_item.link)
        motherboard_techspecs += [MotherboardTechSpec(id=None, mb_item_id=motherboard_item.id, type=type, text=text, updated_at=None)
                                  for type, text in rows]
    return motherboard_techspecs


def parse_board(board):
    """[(techspec type, text)], one per line of a value."""
    rows = [(MotherboardTechSpec.TYPE_NAME, " ".join(board["Name"].split()))]
    rows += [(MotherboardTechSpec.TYPE_IMAGE, image) for image in board.get("Images") or []]
    for group in board.get("SpecGroups") or []:
        for item in group.get("Items") or []:
            title = "".join((item.get("Name") or "").split()).rstrip("：:").lower()
            if title in SKIPPED_TITLES:
                continue
            if title not in TITLE_TYPES:
                print("Error: galax unknown spec:", item.get("Name"), board["Name"])
            value = html.unescape(re.sub(r"<[^>]+>", " ", item.get("Value") or ""))
            value = re.sub(r"^\s*" + re.escape(title) + r"\t", "", value, flags=re.I)  # "规格\tM-ATX(244*214mm)": the title once more
            for line in value.split("\n"):
                line = re.sub(r"(?i)^n?tel(?=\s|[A-Z]\d)", "Intel", " ".join(line.split()))  # "ntel Core Ultra 200系列"
                line = re.sub(r"(?i)^intel(?=[A-Z]\d{2,3}\b)", "Intel ", line)               # "IntelZ890"
                if line:
                    rows.append((line_type(line, TITLE_TYPES.get(title, MotherboardTechSpec.TYPE_OTHER)), line))
    return list(dict.fromkeys(rows))


def line_type(line, type):
    """Two boards have the values moved by one row: the socket under the chipset, the memory under the CPU."""
    if type not in (MotherboardTechSpec.TYPE_CHIPSET, MotherboardTechSpec.TYPE_CPU_SOCKET, MotherboardTechSpec.TYPE_CPU, MotherboardTechSpec.TYPE_MEMORY):
        return type
    if re.match(r"\d\s*[x*×]\s*PCI", line, re.I):
        return MotherboardTechSpec.TYPE_EXPANSION_SLOTS
    if re.search(r"DDR\d", line):
        return MotherboardTechSpec.TYPE_MEMORY
    if re.fullmatch(r"(?:(?:Intel|AMD)\s+)?(?:Socket\s+)?(?:LGA\s*)?(?:\d{4}|[AF]M\d\+?)(?:\s*插槽)?", line, re.I):
        return MotherboardTechSpec.TYPE_CPU_SOCKET
    if type == MotherboardTechSpec.TYPE_CPU_SOCKET:
        return MotherboardTechSpec.TYPE_CPU
    return type
