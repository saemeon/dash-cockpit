# API

The public names of each package: its `__all__`. The root package `dash_cockpit`
re-exports `build`, `Backend`, `View`, `Group`, `Lazy`, `MenuItem`, `Page`, `Control`,
`as_backend`, `check_backend` and `build_report`, imported on first use.

## dash_cockpit.core

::: dash_cockpit.core
    options:
      show_if_no_docstring: true

`theme`, the function (its name is also the module's):

::: dash_cockpit.core.theme.theme
    options:
      show_root_heading: true

## dash_cockpit.shell

::: dash_cockpit.shell.app.build
    options:
      show_root_heading: true

## dash_cockpit.kit

::: dash_cockpit.kit

## dash_cockpit.report

Needs the extra `report`.

::: dash_cockpit.report
    options:
      members: [recipe, read, elements, build_report, formats, plugin]

## dash_cockpit.grid

Needs the extra `grid` to move and resize tiles.

::: dash_cockpit.grid

## dash_cockpit.presets

::: dash_cockpit.presets

## dash_cockpit.palette

`plugin` and `Plugin` are imported from `dash_cockpit.palette` on first use.

::: dash_cockpit.palette.ui.plugin
    options:
      show_root_heading: true

::: dash_cockpit.palette.ui.Plugin
    options:
      show_root_heading: true

::: dash_cockpit.palette.commands
    options:
      show_root_heading: true

## dash_cockpit.story

The names below are imported from `dash_cockpit.story` on first use.

::: dash_cockpit.story.core.Step
    options:
      show_root_heading: true

::: dash_cockpit.story.core.Tile
    options:
      show_root_heading: true

::: dash_cockpit.story.core.MODES
    options:
      show_root_heading: true

::: dash_cockpit.story.html.to_html
    options:
      show_root_heading: true

::: dash_cockpit.story.page.layout
    options:
      show_root_heading: true

::: dash_cockpit.story.page.app
    options:
      show_root_heading: true
