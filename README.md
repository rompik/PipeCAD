## PipeCAD - Plant Piping Design Software.

| PipeCAD | **Free Edition** | **Professional Edition** |
| :--- | :--- | :--- |
| Import Catalogue from Excel | :heavy_check_mark: | :heavy_check_mark:   |
| Design Modeling | :heavy_check_mark: | :heavy_check_mark:   |
| Export Piping PCF | :heavy_check_mark: | :heavy_check_mark:   |
| Export Review RVM | :x: | :heavy_check_mark:   |
| Export MTO | :warning: BASIC | :heavy_check_mark: |
| Piping Isometrics Drawing | :warning: BASIC | :heavy_check_mark: |
| Piping Arrangement Drawing | :warning: BASIC | :heavy_check_mark: |
| Nozzle Orientation Drawing | :warning: BASIC | :heavy_check_mark: |

PipeCAD Free Edition is **FREE** to personal, commercial or enterprise use.

PipeCAD Professional Edition is **NOT FREE**, you can send email consult to buy it.

### Python Plugins
PipeCAD provide customization by Python. The python plugins locate in the python/PipeCAD folder.
The Python plugins are open source with **MIT** license.

## PipeCAD Sample

Spooler project:

![PipeCAD Spooler](docs/images/PipeCAD_Spooler.png)

Stabilizer project:

![PipeCAD Spooler](docs/images/PipeCAD_Stabilizer.png)

## Piping Isometrics

PipeCAD generate piping isometric drawing by IsoAlgo:

In Design, Piping > Isometrics > Setup edits the existing
`IsoAlgo/IsoAlgo.opt` file in the PipeCAD installation directory. The editor loads settings
from the file without substituting built-in defaults. Use **Choose
configuration...** to select another `.opt` or `.json` file; the selected
file's settings and path are then shown in the editor. Unsaved edits must be
discarded before switching files. **Save** writes to the current configuration;
**Save as...** prompts for a destination and saves a copy, which becomes the
active configuration.
Select a section on the left to edit its fields. Non-empty arrays of objects
are shown as editable tables with add, remove, and row-order controls; other
arrays can be edited using their individual items. In SheetLayout, the
standard sheet size selector applies IsoAlgo's A1–A4 indices and fills in the
width and height in millimetres; custom dimensions remain editable. IsoAlgo
drawing generation through the Create Isometrics dialog is not yet implemented.

![PipeCAD ISO](docs/images/PipeCAD-ISO-03.png)
![PipeCAD ISO](docs/images/PipeCAD-ISO-04.png)

## PipeCAD User Guide

How to use PipeCAD? Please refer to the [PipeCAD User Guide](docs/user_guide_en.md). [中文版](docs/user_guide_zh.md)

## PipeCAD Dev Guide

If you want to develop plugins for PipeCAD, or want to use AI to develop PipeCAD plugins, please refer to AI agent skill  `pipecad-dev-python`: [pipecad-dev-python](skills/pipecad-dev-python/SKILL.md)
