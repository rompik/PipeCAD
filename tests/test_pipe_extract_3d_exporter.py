import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODULE = (
    ROOT
    / "python"
    / "PipeCAD"
    / "Design"
    / "Piping"
    / "PipeExtract3DExporter.py"
)
spec = importlib.util.spec_from_file_location("pipe_extract_3d_exporter", MODULE)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class Position:
    def __init__(self, x, y, z):
        self.X = x
        self.Y = y
        self.Z = z


class Component:
    Name = "/TUBE-1"
    Type = "TUBI"
    IsValid = True
    Arrive = 1
    Leave = 2
    Pbores = (0.0, 20.0, 30.0)

    def __init__(self, start=None, end=None):
        self.start = start or Position(0, 0, 0)
        self.end = end or Position(100, 0, 0)

    def GetPosition(self, attribute, index, world):
        assert attribute == "Pposition"
        assert world == "WORLD"
        return self.start if index == self.Arrive else self.end


class Branch:
    Name = "/BRAN-1"
    Type = "BRAN"
    IsValid = True

    def __init__(self):
        self.Members = [Component()]


class Pipe:
    Name = "/PIPE-1"
    Type = "PIPE"
    IsValid = True

    def __init__(self):
        self.Members = [Branch()]


class PipeExtract3DExporterTests(unittest.TestCase):
    def test_write_obj_contains_closed_tube_mesh(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "pipe.obj"
            module.write_obj(Pipe(), "WORLD", str(output), sides=8)
            content = output.read_text(encoding="utf-8")

        self.assertTrue(content.startswith("# PipeCAD pipe extract"))
        self.assertEqual(content.count("\nv "), 16)
        self.assertEqual(content.count("\nf "), 18)
        self.assertIn("v 0.000000 -0.000000 -10.000000", content)
        self.assertIn("v 100.000000 -0.000000 -15.000000", content)

    def test_export_pdf3d_runs_converter_and_keeps_output(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            output = directory / "pipe.pdf"
            converter = directory / "converter.py"
            converter.write_text(
                "import pathlib, sys\n"
                "assert pathlib.Path(sys.argv[1]).read_text().startswith("
                "'# PipeCAD')\n"
                "pathlib.Path(sys.argv[2]).write_bytes(b'%PDF-1.7\\n3D')\n",
                encoding="utf-8",
            )
            command = '"%s" "%s" "{source}" "{output}"' % (
                sys.executable,
                converter,
            )

            result = module.export_pdf3d(
                Pipe(), "WORLD", str(output), converter=command
            )

            self.assertEqual(result, str(output))
            self.assertEqual(output.read_bytes(), b"%PDF-1.7\n3D")
            self.assertEqual(list(directory.glob("pipecad-*.obj")), [])

    def test_export_pdf3d_preserves_existing_file_when_conversion_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            output = directory / "pipe.pdf"
            output.write_bytes(b"existing")
            converter = directory / "converter.py"
            converter.write_text("import sys\n", encoding="utf-8")
            command = '"%s" "%s" "{source}" "{output}"' % (
                sys.executable,
                converter,
            )

            with self.assertRaisesRegex(
                module.PipeExtract3DExportError, "did not create"
            ):
                module.export_pdf3d(
                    Pipe(), "WORLD", str(output), command
                )

            self.assertEqual(output.read_bytes(), b"existing")

    def test_write_obj_rejects_zero_length_components(self):
        pipe = Pipe()
        pipe.Members[0].Members[0] = Component(
            Position(1, 2, 3), Position(1, 2, 3)
        )

        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(
                module.PipeExtract3DExportError, "zero-length"
            ):
                module.write_obj(
                    pipe, "WORLD", str(Path(directory) / "pipe.obj")
                )


if __name__ == "__main__":
    unittest.main()
