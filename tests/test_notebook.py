"""The saved notebook matches the package sources and runs from top to bottom."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import build_notebook  # noqa: E402


def _writefile_cells(cells):
    prefix = "%%writefile geb_systems/"
    return {
        c["source"][0].split("/", 1)[1].strip(): "".join(c["source"][1:])
        for c in cells
        if c["cell_type"] == "code" and c["source"] and c["source"][0].startswith(prefix)
    }


class EmbeddedSourceTests(unittest.TestCase):
    def test_every_module_is_embedded_unchanged(self):
        cells = build_notebook.build_cells()
        embedded = _writefile_cells(cells)
        self.assertEqual(sorted(embedded), sorted(f"{m}.py" for m in build_notebook.MODULES))
        for name, text in embedded.items():
            on_disk = (ROOT / "geb_systems" / name).read_text(encoding="utf-8")
            self.assertEqual(text.rstrip("\n"), on_disk.rstrip("\n"), name)

    def test_every_package_module_is_listed(self):
        on_disk = {p.stem for p in (ROOT / "geb_systems").glob("*.py")}
        self.assertEqual(on_disk, set(build_notebook.MODULES))

    def test_first_code_cell_installs_lark(self):
        cells = build_notebook.build_cells()
        first = next(c for c in cells if c["cell_type"] == "code")
        self.assertEqual("".join(first["source"]), '%pip install -q "lark>=1.2,<2"')

    def test_notebook_ends_with_things_to_try(self):
        last = build_notebook.build_cells()[-1]
        self.assertEqual(last["cell_type"], "markdown")
        self.assertTrue("".join(last["source"]).startswith("## Things to try"))

    def test_cells_carry_no_output(self):
        for cell in build_notebook.build_cells():
            if cell["cell_type"] == "code":
                self.assertEqual(cell["outputs"], [])
                self.assertIsNone(cell["execution_count"])

    def test_saved_file_matches_the_builder(self):
        saved = json.loads(build_notebook.NOTEBOOK.read_text(encoding="utf-8"))
        built = build_notebook.build_notebook()
        self.assertEqual(saved, built)
        self.assertEqual(saved["nbformat"], 4)


class ExecutionTests(unittest.TestCase):
    def test_saved_notebook_runs_without_error(self):
        import nbformat
        from nbclient import NotebookClient

        nb = nbformat.read(str(build_notebook.NOTEBOOK), as_version=4)
        with tempfile.TemporaryDirectory() as tmp:
            client = NotebookClient(
                nb, kernel_name="python3", resources={"metadata": {"path": tmp}}, timeout=120
            )
            client.execute()
        for cell in nb.cells:
            if cell.cell_type == "code":
                for out in cell.outputs:
                    self.assertNotEqual(out.get("output_type"), "error")


if __name__ == "__main__":
    unittest.main()
