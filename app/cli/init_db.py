import click
from app.db import init_db


@click.command()
def init():
    """Initialize the database with all required tables."""
    click.echo("Initializing database...")
    init_db()
    click.echo("Database initialized successfully!")
    click.echo("Database location: data/app.db")


if __name__ == "__main__":
    init()
