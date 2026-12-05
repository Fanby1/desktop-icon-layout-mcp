# Windows Desktop Icon Layout MCP

A local Windows MCP server that arranges desktop icons in four zones: apps on the left, games at the top, folders at the bottom, and loose files on the right. It fits compact rectangular blocks with empty grid rows or columns between neighboring groups. It uses the Windows Shell `IFolderView` API to update view coordinates.

## Requirements

- Windows with Explorer running in the signed-in interactive desktop session
- Python 3.9 or newer and Windows PowerShell 5.1
- A primary work area large enough for the current icon grid. The planner targets one work area.
- Desktop **Auto arrange icons** turned off. **Align icons to grid** may stay on.

## Command line

Run these from the repository directory:

```powershell
python server.py preview
python server.py apply
python server.py restore
```

The preview prints the proposed grid coordinates. Apply saves the prior positions, sets the new positions, reads them back, and attempts rollback on a mismatch. Restore expects the same set of desktop icons. The backup is stored in `%LOCALAPPDATA%\DesktopIconLayoutMCP` by default. Set `DESKTOP_LAYOUT_STATE` to use a different local directory. Backups contain local paths and should stay private.

The classifier recognizes common shortcuts, folders, installers and a starter list of game names. Pass `--overrides path.json` to preview or apply a JSON map such as `{"My game":"game","Website":"app"}`. Keys are desktop display names. Valid values are `game`, `app`, `folder` and `file`.

For a custom application order, set `DESKTOP_LAYOUT_APP_ORDER` to the path of a JSON array of desktop display names. When the desktop has no loose files, set `DESKTOP_LAYOUT_APP_SECTIONS` to the path of a JSON array of five name arrays to arrange the applications in five blocks separated by empty grid lines. List every application once, in the order you want it displayed. For example, a section file can look like `[["System App"],["Office App"],["Editor"],["Remote Client"],["Messenger"]]` on a desktop with those five applications. Preview before applying, especially after adding or deleting shortcuts.

## MCP

Configure a local stdio server with command `python` and the absolute path to `server.py` as its first argument. Example for Codex TOML:

```toml
[mcp_servers.desktop_icons]
command = "python"
args = ['C:\path\to\desktop-icon-layout-mcp\server.py']
```

Tools are `preview`, `apply`, and `restore`. Preview and apply both accept an optional `overrides` map. This server writes only layout coordinates and its own backups. It has no network dependency.

Microsoft documents [the supported desktop icon positioning API](https://devblogs.microsoft.com/oldnewthing/20211122-00/?p=105948).

