import unittest

from parsers.galax.motherboard_support import parse_support_lists
from parsers.galax.motherboard_techspec import parse_board
from utils.support_entities import chipset_name, cpu_from_row, drop_impossible_cpu_links, max_memory_gb, memory_from_row, memory_slots


def board(*items, **lists):
    return {"Name": "B760M-K  D5", "Images": ["https://file2/1/-1"], "SpecGroups": [{"Items": [{"Name": n, "Value": v} for n, v in items]}], **lists}


class TestGalaxParser(unittest.TestCase):
    def test_specs(self):
        rows = parse_board(board(("型号", "another board"), ("芯片组：", "IntelZ890"), ("CPU插座", "CPU插座\tSocket LGA 1700"), ("规格", "规格\tM-ATX(233*210mm)"),
                                 ("内存规格", "双通道DDR4 2133-3200MHz\n2*DIMM可扩展至64GB")))
        self.assertEqual(rows, [("name", "B760M-K D5"), ("image", "https://file2/1/-1"), ("chipset", "Intel Z890"), ("cpu_socket", "Socket LGA 1700"),
                                ("form_factor", "M-ATX(233*210mm)"), ("memory", "双通道DDR4 2133-3200MHz"), ("memory", "2*DIMM可扩展至64GB")])

    def test_values_moved_by_one_row(self):
        rows = parse_board(board(("芯片组", "Socket LGA 1700"), ("CPU插座", "Intel 第12代 赛扬/奔腾/Core i3/i5/i7/i9"),
                                 ("CPU支持", "2*DIMM DDR5 4800/....../7200 最大支持64GB"), ("内存规格", "1 x PCIe 4.0x16 扩展卡插槽")))
        self.assertEqual([type for type, _ in rows[2:]], ["cpu_socket", "cpu", "memory", "expansion_slots"])

    def test_rows_with_two_parts(self):
        rows = parse_support_lists(board(SupportCPUs=[{"Name": "RYZEN 9", "CPUModel": "3900X(T)"}],
                                         SupportDDRs=[{"PartNumber": "A1 /  A2"}, {"PartNumber": "/"}, {"PartNumber": "HX4/16"}]))
        self.assertEqual([row.get("CPUModel") or row.get("PartNumber") for _, row in rows], ["3900X", "3900XT", "A1", "A2", "HX4/16"])

    def test_cpu(self):
        for name, model, number, socket, key, full in [
            ("Ultra 9", "Arrow Lake", "U9-285K", "LGA1851", "INTEL|285K", "Core Ultra 9-285K"),
            ("Celeron", "Alderlake", "i3-12100F", "LGA1700", "INTEL|12100F", "Core i3-12100F"),
            ("Pentium", "G4500T", "Skylake", "LGA1151", "INTEL|G4500T", "Pentium G4500T"),
            ("Core i5", "5-7400T", "KabyLake", "LGA1151", "INTEL|7400T", "Core i5-7400T"),
            ("RYZEN 5", "ZEN", "1500x", "AM4", "AMD|1500X", "Ryzen 5 1500X"),
            ("RYZEN 7", "Renoir", "PRO 4750G", "AM4", "AMD|PRO 4750G", "Ryzen 7 PRO 4750G"),
            ("A8", "Bristol Ridge", "9600", "AM4", "AMD|A8-9600", "A8-9600"),
            ("A-Series", "Kaveri", "A10 PRO-7800B", "FM2+", "AMD|A10-7800B", "A10-7800B"),
            ("A8", "Bristol Ridge", "A8-9600", "AM4", "AMD|A8-9600", "A8-9600"),
            ("Athlon X4", "Kaveri", "860K", "FM2+", "AMD|860K", "Athlon X4 860K"),
        ]:
            entity, _ = cpu_from_row({"Name": name, "Model": model, "CPUModel": number, "TDPW": "65"}, "", socket)
            self.assertEqual((entity["key"], entity["name"], entity["tdp"]), (key, full, "65W"))

    def test_typing_errors_of_cpu_lists(self):
        links = {(1, "10900T"): {}, (2, "10900T"): {}, (3, "955"): {}, (4, "NEW"): {}}
        boards = {"10900T": {"LGA1200": set(range(20, 29)), "LGA1700": {1}}, "955": {"AM3": set(range(30, 39)), "AM2+": {3}},
                  "NEW": {"LGA1851": {5}, "LGA1700": {4}}}
        cpus = {"10900T": {"socket": "LGA1700"}, "955": {"socket": "AM3"}, "NEW": {"socket": "LGA1700"}}
        dropped = drop_impossible_cpu_links(cpus, links, boards, {1: "LGA1700", 2: "LGA1200", 3: "AM2+", 4: "LGA1700"})
        self.assertEqual((dropped, len(links), cpus["10900T"]["socket"]), ([(1, "10900T")], 3, "LGA1200"))

    def test_memory(self):
        def parse(brand, part, timing="CL18-22-22-42", capacity="16G*2"):
            return memory_from_row({"Brand": brand, "Model": "DDR5", "PartNumber": part, "Speed": "6400MHz", "Particle": "/", "TimeSeries": timing,
                                    "Capacity": capacity}, None)
        entity, _ = parse("美商海盗船 (CORSAIR)", "CM4X8GD4000Z18K2-CN 1.35V", "默频：CL40-39-39-77 XMP/EXPO：CL32-39-39-90", "16GB×2")
        self.assertEqual([entity[field] for field in ("key", "type", "speed", "voltage", "timing", "chip")],
                         ["CORSAIR|CM4X8GD4000Z18K2-CN|2X16GB", "DDR5", "6400", "1.35V", "32-39-39-90", None])
        self.assertEqual(parse("影驰", "星曜 DDR4-3600 8G C18 1.35V", "后续补充", "16GX1")[0]["key"], "GALAX|星曜 DDR4-3600 8G C18|16GB")
        self.assertIsNone(parse("威刚 (XPG)", "影驰 6800(34)"))
        for brand, vendor in [("芝奇G·SKILL", "G.SKILL"), ("十铨(Team)", "TEAM"), ("宏基掠夺者 （PREOATOR）", "PREDATOR"), ("Tt(Thermaltake)", "Thermaltake")]:
            self.assertEqual(parse(brand, "X1")[0]["vendor"], vendor)

    def test_board_texts(self):
        for text, slots, size in [("2*DIMM可扩展至64GB", 2, 64), ("支持DDR5*4内存，最大128GB", 4, 128), ("DDR4*8GB", None, None), ("4*DDR5 支持XMP EXPO 7600+MT/s", 4, None),
                                  ("2 x DIMM DDR4 2133/……/4000 最大支持64GB", 2, 64)]:
            self.assertEqual((memory_slots([text]), max_memory_gb([text])), (slots, size))
        self.assertEqual([chipset_name([text]) for text in ("Intel H310C", "H310M战将D4", "联盟B860M Wi-Fi", "B450AC")], ["H310", "H310", "B860", None])


if __name__ == "__main__":
    unittest.main()
