# EZCAD Auto Layout Tool Design

## Purpose

Build a local desktop tool for EZCAD 2.7.6 operators. The tool receives an order number from a barcode scanner, finds matching material files, applies layout rules based on filename keywords, asks the operator to confirm the result, and then imports the materials into EZCAD.

The tool must not modify the EZCAD installation directory. It runs as an independent utility from this project.

## Confirmed Context

- EZCAD executable: `C:\Users\Administrator\Desktop\2.7.6定制版\EzCad2.exe`
- Default material root: `C:\Users\Administrator\Desktop\ERP\素材`
- Project root: `C:\Users\Administrator\Documents\Ezcad2.7.6`
- Material matching rule: filename contains the scanned order number.
- Material types: mixed bitmap and vector files.
- Multi-material layout rule: filename keyword maps to a saved layout position.
- Operator confirmation is required before importing to EZCAD.

## Supported File Types

Bitmap files:

- `.png`
- `.jpg`
- `.jpeg`
- `.bmp`
- `.gif`
- `.tif`
- `.tiff`

Vector files:

- `.dxf`
- `.plt`
- `.ai`
- `.svg`

Bitmap files are imported through EZCAD bitmap import. Vector files are imported through EZCAD vector import.

## User Interface

The first version is a Windows desktop GUI.

Main controls:

- Order number input. Barcode scanner input is treated as normal keyboard input.
- Material root path selector. The default value is `C:\Users\Administrator\Desktop\ERP\素材`, and the operator can change it.
- Search button.
- Search results table.
- Layout rule table.
- Preview/confirmation button.
- Import to EZCAD button.

Search results table columns:

- File name
- Full path
- File type
- Matched layout rule
- X
- Y
- Width
- Height
- Rotation
- Status

Layout rule table columns:

- Keyword
- X
- Y
- Width
- Height
- Rotation
- Note

Rules are maintained in the operation page. A rule matches a material when the material filename contains the rule keyword.

## Workflow

1. Operator scans or types an order number.
2. Operator confirms or changes the material root path.
3. Tool recursively scans the material root.
4. Tool keeps files whose filenames contain the order number.
5. Tool classifies each file as bitmap or vector by extension.
6. Tool matches each file against layout rules by filename keyword.
7. Tool shows all matched files in the results table.
8. If any file has no layout rule, the tool marks it as blocked and does not allow direct import.
9. Operator opens the confirmation dialog.
10. Confirmation dialog shows order number, material files, matched rules, position values, and import type.
11. Operator confirms.
12. Tool starts EZCAD if it is not already running.
13. Tool imports bitmap files with EZCAD bitmap import and vector files with EZCAD vector import.

## Confirmation Dialog

The confirmation dialog must show enough information to prevent wrong layout operations:

- Order number
- Material root
- Each material full path
- Import type: bitmap or vector
- Matched rule keyword
- X
- Y
- Width
- Height
- Rotation

The import operation runs only after operator confirmation.

## EZCAD Automation Strategy

The first version uses external Windows automation instead of modifying EZCAD files or reverse engineering EZCAD internals.

Automation sequence:

- Start `EzCad2.exe` if needed.
- Bring EZCAD to the foreground.
- For bitmap materials, trigger the EZCAD bitmap import shortcut.
- For vector materials, trigger the EZCAD vector import shortcut.
- Fill the Windows file-open dialog with the selected material path.

Known EZCAD import shortcuts from the local language file:

- Bitmap import: `Ctrl+W`
- Vector import: `Ctrl+B`

Position writing is treated as a second-stage capability. If EZCAD object property controls can be reliably located, the tool will write X, Y, width, height, and rotation automatically. If not, the first version will still provide a confirmed layout checklist and complete automatic material import.

## Data Persistence

The tool stores local configuration under the project directory:

- Material root path.
- Layout rules.
- EZCAD executable path.

The preferred storage format is JSON because the data is small, local, and easy to inspect.

Planned config file:

- `config/settings.json`

## Error Handling

No matching material:

- Show a clear message that no file matched the order number.
- Keep the order number in the input box for correction or rescanning.

Unsupported file type:

- Show the file as unsupported.
- Do not import it.

No matching layout rule:

- Mark the row as blocked.
- Require the operator to add or edit a rule before import.

EZCAD executable missing:

- Show the configured path.
- Ask the operator to choose the correct `EzCad2.exe`.

EZCAD import dialog not detected:

- Stop the automation.
- Show which file failed.
- Do not continue silently.

## Testing Plan

Test search logic with temporary material files:

- Filename contains order number.
- Filename does not contain order number.
- Mixed bitmap and vector extensions.
- Unsupported extensions.
- Multiple files for one order.

Test rule matching:

- Keyword matches filename.
- Multiple rules exist.
- No rule matches.

Test config:

- Default material path exists in settings.
- Updated material path persists.
- Layout rules persist.

Test GUI startup:

- Main window opens.
- Required fields are visible.
- Default EZCAD path and material root are loaded.

Manual integration test:

- Start EZCAD import with one bitmap file.
- Start EZCAD import with one vector file.
- Confirm that wrong or missing layout rules block import.

## First Implementation Scope

Included:

- Desktop GUI.
- Config persistence.
- Material search by order number.
- Rule management in the page.
- Confirmation dialog.
- EZCAD launch.
- Import automation for bitmap and vector files.

Excluded from first pass unless reliable during implementation:

- Direct editing of EZD binary files.
- Reverse engineering EZCAD DLL APIs.
- Batch marking or laser execution.
- Automatic coordinate writing if EZCAD controls are not stable.

## Recommendation

Implement the independent desktop tool first. This has the lowest cost and highest return because it avoids modifying EZCAD internals while still removing the highest-frequency manual work: finding materials, matching layout positions, confirming the job, and starting import.
