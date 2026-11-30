# Pipe Extracts: 3D PDF

The **Pipe Extracts** dialog exports selected `PIPE` elements as interactive
3D PDF files. Add a pipe by selecting it, or one of its branches, in PipeCAD and
pressing **Add Pipe**. The dialog exports one PDF per selected pipe into the
configured output directory.

The **IsoAlgo Directory** field defaults to the `IsoAlgo` folder in the
PipeCAD application directory and can be changed using the browse button. It is
not used by the current 3D PDF export.

## Converter configuration

PipeCAD does not contain a PDF 3D writer in its public Python API. Before using
the export, configure an OBJ-to-3D-PDF command in the
`PIPECAD_PDF3D_CONVERTER` environment variable. The command must accept
`{source}` and `{output}` placeholders; if they are omitted, the temporary OBJ
path and output PDF path are appended as arguments.

Example:

```powershell
$env:PIPECAD_PDF3D_CONVERTER = '"C:\Tools\pdf3d.exe" --input "{source}" --output "{output}"'
```

The converter must write a real 3D PDF containing the source mesh at the
requested output path. Pipe Extracts checks its exit code and verifies that a
non-empty output file was created. Conversion failures are shown in the
dialog.

## Generated geometry

PipeCAD pipe branches are converted to a temporary OBJ mesh. Each component is
represented by a tube with closed end faces, using its arrival and leave
P-points and available bores. A converter that supports OBJ and PDF 3D is
required for the final PDF step.
