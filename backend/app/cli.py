"""Maintenance commands: `python -m app.cli <command>`."""

import json
from pathlib import Path
from typing import Annotated

import typer

from app.main import create_app

cli = typer.Typer(no_args_is_help=True, add_completion=False)


@cli.callback()
def main() -> None:
    """Invoicing backend maintenance commands."""


@cli.command("export-openapi")
def export_openapi(
    output_path: Annotated[Path, typer.Argument(help="Where to write the OpenAPI JSON.")],
) -> None:
    """Write the API's OpenAPI schema for the frontend's type generator.

    Args:
        output_path: Destination file; parent folders are created.

    Raises:
        OSError: The file cannot be written.

    Returns:
        None.
    """
    schema = create_app().openapi()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
    typer.echo(f"Wrote {output_path}")


if __name__ == "__main__":
    cli()
