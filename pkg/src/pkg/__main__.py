"""CLI entrypoint for PKGB."""

from pkg.cli.app import app


def main() -> None:
    """Run the Typer CLI app."""
    app()


if __name__ == "__main__":
    main()
