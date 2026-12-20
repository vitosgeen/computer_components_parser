import json
import unittest

from parsers.colorful.motherboard_support import parse_support_lists
from parsers.colorful.motherboard_techspec import parse_attributes
from utils.support_entities import colorful_part_number, colorful_vendor, cpu_from_row, form_factor_name, max_memory_gb, memory_from_row, memory_slots


def memory(**columns):
    return {"Speed": "6000", "Module Supplier": "G.SKILL", "Capacity": "16G", "Module P/N.": "F5-1", "SS/DS": "SS", "Voltage": "1.35V",
            "Memory socket support": "1.2", "XMP": "V", "Native": "4800", "RGB": "N/A", **columns}


class TestColorfulParser(unittest.TestCase):
    def test_attributes(self):
        rows = parse_attributes([
            {"title": "Product image", "content": "/en/a.png"},
            {"title": "Configuration", "content": "ATX|305mm x 244mm"},
            {"title": "Processor", "content": "Supports the LGA 1700 slot, Pentium &reg;|(*Please visit the Colorful official website)"},
            {"title": "chipset", "content": "Intel Z170"},
            {"title": "Something", "content": None},
        ])
        self.assertEqual(rows, [("image", "https://www.colorfulgroup.com/en/a.png"), ("form_factor", "ATX"), ("form_factor", "305mm x 244mm"),
                                ("cpu", "Supports the LGA 1700 slot, Pentium ®"), ("chipset", "Intel Z170")])

    def test_lists(self):
        rows = parse_support_lists([
            {"test_type": "1", "content": json.dumps([{"Mudule Suplier": "TEAM", "SIZE": "8G", "of Ranks\r\nx DRAM\r\ndevices": "1R*8", "Module P/N.": " A B\r\n"}])},
            {"test_type": "1", "content": json.dumps([{"Speed ": "not shown on the site"}])},
            {"test_type": "0", "content": None},
            {"test_type": "2", "content": "{broken"},
        ])
        self.assertEqual(rows, [("memory", {"Module Supplier": "TEAM", "Capacity": "8G", "Ranks x DRAM devices": "1R*8", "Module P/N.": "A B",
                                            "Memory socket support": ""})])

    def test_column_names(self):
        def parse(test_type, row):
            return parse_support_lists([{"test_type": test_type, "content": json.dumps([row, {"频率": "a note"}])}])[0][1]
        self.assertEqual(parse("0", {"供货商": "Intel", "CPU Model": "I5-14400", "TDP": "65W", "从该版本BIOS开始支持": "1003"}),
                         {"Supplier": "Intel", "CPU Model": "I5-14400", "Wattage": "65W", "BIOS edition": "1003"})
        self.assertEqual(parse("1", {"频率": "6000", "品牌名称": "TEAM", "容量": "16G", "__EMPTY": "1,2"}),
                         {"Speed": "6000", "Module Supplier": "TEAM", "Capacity": "16G", "Memory socket support": "1,2"})
        self.assertEqual(parse("1", {"XMP": "6000", "Brand": "TEAM", "Memory socket support": "2", "__EMPTY": "x", "XMP_1": "V"}),
                         {"XMP": "V", "Module Supplier": "TEAM", "Memory socket support": "2", "Speed": "6000"})

        self.assertEqual(parse("1", {"Speed": "6000", "Frequency": "", "Brand": "TEAM"})["Speed"], "6000")

    def test_cpu(self):
        for supplier, model, key, name in [
            ("Intel", "I5-14400", "INTEL|14400", "Core i5-14400"),
            ("Intel", "Ultra 9-285T", "INTEL|285T", "Core Ultra 9-285T"),
            ("AMD ", " Ryzen 9 7900", "AMD|7900", "Ryzen 9 7900"),
            ("Intel", "Celeron G6900", "INTEL|G6900", "Celeron G6900"),
            ("Intel", "300", "INTEL|300", "300"),
            ("Intel", "G5900 Celeron", "INTEL|G5900", "Celeron G5900"),
            ("AMD", "Ryzen3 4350GE", "AMD|PRO 4350GE", "Ryzen 3 PRO 4350GE"),
            ("AMD", "Ryzen AI 5 435G", "AMD|435G", "Ryzen AI 5 435G"),
        ]:
            entity, link = cpu_from_row({"Supplier": supplier, "CPU Model": model, "L3 Cache": "36MB", "Stepping": "B0", "BIOS edition": "1003"}, "", None)
            self.assertEqual((entity["key"], entity["name"], entity["l3"], link["bios"]), (key, name, "36MB", "1003"))

    def test_memory(self):
        entity, link = memory_from_row(memory(**{"Speed": "5600原生", "Capacity": "24GB*2", "Voltage": "1.40 ", "Memory socket support": "1，2，4",
                                                 "CPU Series": "Ryzen 9000 Series CPU"}), "DDR5")
        self.assertEqual((entity["key"], entity["total_gb"], entity["speed"], entity["voltage"], entity["xmp_expo"], entity["type"]),
                         ("G.SKILL|F5-1|2X24GB", 48, "5600", "1.40V", "XMP", "DDR5"))
        self.assertEqual((link["dimm"], link["note"]), ("1,2,4", "Ryzen 9000 Series CPU"))
        entity, link = memory_from_row(memory(**{"XMP": "N/A", "Memory socket support": "V"}), None)
        self.assertEqual((entity["key"], entity["xmp_expo"], link["dimm"]), ("G.SKILL|F5-1|16GB", None, None))

    def test_vendor_and_part_number(self):
        for vendor, name in [("G.SKILL (芝奇)", "G.SKILL"), ("IGAME（影系列）", "COLORFUL"), ("COLOFUL", "COLORFUL"), ("CLOORFUL", "COLORFUL"),
                             ("COLORFIR-E", "COLORFUL"), ("威刚（XPG)", "ADATA"), ("A-DATA(XPG)", "ADATA"), ("CORSAIR", "CORSAIR"), ("CQ-储奇", "CHUQI"),
                             ("SK Hynix", "SK Hynix"), ("V-Color", "V-Color"), ("TEAM-711", "TEAM"), ("GALAX", "GALAX"), ("Crucial（英睿达）", "Crucial")]:
            self.assertEqual(colorful_vendor(vendor), name)
        for part, vendor, number in [("BA16G5200D5TP40R-K81C03（标签） BA16G5200D5TP40R（CPU-Z）", "COLORFUL", "BA16G5200D5TP40R"),
                                     ("CD16G3200D4NZ22 MA1C02", "COLORFUL", "CD16G3200D4NZ22"), ("KF556C40BBK2-32(标签) KF556C40-16(CPU_Z)", "Kingston", "KF556C40BBK2-32"),
                                     ("CMK32GX5M2B5200C40", "CORSAIR", "CMK32GX5M2B5200C40")]:
            self.assertEqual(colorful_part_number(part, vendor), number)
        for capacity, size in [("16", "16GB"), ("8*4", "4x8GB"), ("64C", "64GB"), ("16GB *1", "16GB"), ("16G*4", "4x16GB")]:
            self.assertEqual(memory_from_row(memory(Capacity=capacity), None)[0]["size"], size)
        self.assertEqual(memory_from_row(memory(Speed="X6400 E6000"), None)[0]["speed"], "6400")

    def test_board_texts(self):
        for text, slots in [("4 DDR4 memory sockets are provided, which can support up to 128 GB of memory", 4), ("Four DDR5 memory sockets are provided", 4),
                            ("2*DIMMs,supports DDR4 3200", 2), ("2*DDR4 SO-DIMM slots", 2), ("2 DIMM slots，support DDR 4", 2),
                            ("2 x DIMM slots, max. 128GB; lower speed when four DIMMs are installed", 2),
                            ("2 DIMM slots, support DDR 5 DIMMs", 2), ("DDR4 3200 MHz, 1 DIMM per channel", None)]:
            self.assertEqual(memory_slots([text]), slots)
        self.assertEqual(max_memory_gb(["4 DDR5 memory sockets are provided, which can support up to 192 GB of memory (a single socket can support up to 48 GB of memory)"]), 192)
        self.assertEqual([form_factor_name([t]) for t in ("M-ATX", "245*205mm mATX", "170 x 180mm ITX", "Nano-ITX")],
                         ["Micro ATX", "Micro ATX", "Mini-ITX", None])


if __name__ == "__main__":
    unittest.main()
