import unittest

from parsers.evga.motherboard_page import parse_boards
from parsers.evga.motherboard_support import parse_support_tables
from utils.support_entities import cpu_from_row, evga_dimm_count, memory_from_row

PAGE = """
<h2 class="accordion-button"><button aria-controls="panel-Z790-kingpin"><span class="icon"></span> EVGA Z790 DARK K|NGP|N
<span class="part-number">(121-RL-E799-KR)</span></button></h2>
<div class="accordion-content" id="panel-Z790-kingpin"><h4>CPU Compatibility</h4>
<table><tr><th>Part Number</th><th>Core Count</th><th>Frequency</th><th>PCIe Support</th><th>BIOS</th></tr>
<tr><td colspan="5">Raptor Lake-S</td></tr>
<tr><td>Core ??i9-13900K</td><td>8+16 Cores (32 Threads)</td><td>3.0 GHz P-Core</td><td>20 PCIe Gen5</td><td>1.00</td></tr></table>
<h4>Memory Compatibility</h4>
<table><tr><th>Vendor</th><th>Part Number</th><th>DIMM</th></tr><tr><td>CORSAIR</td><td>CMK1</td><td>2+4</td></tr><tr><td>broken</td><td>row</td></tr></table></div>
<h2 class="accordion-button"><button aria-controls="no-such-panel">EVGA X <span class="part-number">(1)</span></button></h2>
"""


def cpu(part, **columns):
    return cpu_from_row({"Part Number": part, **columns}, "AMD" if "Ryzen" in part else "Intel", None)


def memory(part="CMK64GX4M2D3000C16", size="32G", total="64G", speed="3000 MHz", voltage="1.35V", dimm="1+2"):
    return {"Vendor": "CORSAIR", "Part Number": part, "DIMM Size (Gb)": size, "Total Size (Gb)": total,
            "Frequency": speed, "Timing": "16-20-20-38", "Voltage": voltage, "DIMM": dimm, "BIOS": "1.06"}


class TestEvgaParser(unittest.TestCase):
    def test_page(self):
        boards = parse_boards(PAGE)
        self.assertEqual([(b["part_number"], b["title"], b["link"]) for b in boards],
                         [("121-RL-E799-KR", "EVGA Z790 DARK K|NGP|N", "https://www.evga.com/support/motherboard/#panel-Z790-kingpin")])
        rows = parse_support_tables(boards[0]["panel"])
        self.assertEqual([type for type, _ in rows], ["cpu", "memory"])
        self.assertEqual((rows[0][1]["Part Number"], rows[0][1]["notice"]), ("Core i9-13900K", "Raptor Lake-S"))

    def test_cpu(self):
        for part, key, name in [
            ("Core i9-13900K", "INTEL|13900K", "Core i9-13900K"),
            ("Core i9 10900KF", "INTEL|10900KF", "Core i9-10900KF"),
            ("Ryzen 7 PRO 4700G", "AMD|PRO 4700G", "Ryzen 7 PRO 4700G"),
            ("Xeon E5-1620 V3", "INTEL|E5-1620 V3", "Xeon E5-1620 V3"),
            ("XEON W-3175X", "INTEL|W-3175X", "Xeon W-3175X"),
            ("G4400T", "INTEL|G4400T", "G4400T"),
        ]:
            entity, _ = cpu(part)
            self.assertEqual((entity["key"], entity["name"]), (key, name))
        entity, link = cpu("Core i9-13900K", **{"Core Count": "8+16 Cores (32 Threads)", "Frequency": "3.0 GHz P-Core", "BIOS": "1.19**"})
        self.assertEqual((entity["cores"], entity["frequency"], link["bios"]), (24, "3.0 GHz", "1.19"))

    def test_memory(self):
        entity, link = memory_from_row(memory(part="*CMK64GX4M2D3000C16"), None)
        self.assertEqual((entity["key"], entity["type"], entity["speed"]), ("CORSAIR|CMK64GX4M2D3000C16|32GB", "DDR4", "3000"))
        self.assertEqual(link["dimm"], "2,4")
        # a Z97 list: no voltage, so the type is the board's
        self.assertEqual(memory_from_row(memory(speed="2000MHz", voltage=""), "DDR3")[0]["type"], "DDR3")
        self.assertEqual(memory_from_row(memory(speed="2133 MHz", voltage="1.65V"), None)[0]["type"], None)
        # the board's type wins over the guess from speed and voltage
        self.assertEqual(memory_from_row(memory(speed="6000 MHz", voltage="1.35V"), "DDR5")[0]["type"], "DDR5")
        self.assertEqual(memory_from_row({**memory(), "notice": "ECC RDIMM", "CPU": "SKX"}, None)[1]["note"], "ECC RDIMM SKX")

    def test_dimm_count(self):
        for dimm, size, total, count in [("1+2", "8", "16", "2"), ("1~4", "8G", "32G", "4"), ("1-8", "8", "64", "8"),
                                         ("1+3+5+7", "8", "32", "4"), ("2+4", "4", "16", None), ("", "8", "16", None)]:
            self.assertEqual(evga_dimm_count(memory(dimm=dimm, size=size, total=total)), count)


if __name__ == "__main__":
    unittest.main()
