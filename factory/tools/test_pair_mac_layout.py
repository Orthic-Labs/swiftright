#!/usr/bin/env python3
"""pair.py picks the Mac build by the case's source layout: python3 factory/tools/test_pair_mac_layout.py"""
import sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pair


class MacLayout(unittest.TestCase):
    def layout(self, target):
        case = Path(tempfile.mkdtemp())
        (case / "mac-source/Sources" / target).mkdir(parents=True)
        (case / "mac-source/Package.swift").write_text("")
        return pair.uses_swiftpm(case)

    def test_machost_package_builds_with_swiftpm(self):
        self.assertTrue(self.layout("MacHost"))

    def test_other_layouts_compile_with_swiftc(self):   # #100: FileNotFoundError .../Sources/MacHost/ScalePin.swift
        self.assertFalse(self.layout("FactoryProbe"))


if __name__ == "__main__":
    unittest.main()
