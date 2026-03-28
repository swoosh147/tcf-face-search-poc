#!/usr/bin/env python
import click
import logging
from pathlib import Path
from datetime import datetime, timezone

from app.config import source_dir
from app.services.indexer import FaceIndexer


logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@click.command()
@click.option(
    "--input",
    type=click.Path(exists=True, path_type=Path),
    default=None,
    help="Path to directory containing images to index (default: SOURCE_DIR from config)",
)
@click.option(
    "--force",
    is_flag=True,
    help="Force reprocessing of all images, even if already indexed",
)
@click.option("--verbose", "-v", is_flag=True, help="Enable verbose logging")
def index_tcf(input: Path, force: bool, verbose: bool):
    if verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    if input is None:
        input = source_dir

    logger.info(f"Starting face indexing from: {input}")
    logger.info(f"Force mode: {force}")

    try:
        indexer = FaceIndexer(force=force)

        start_time = datetime.now(timezone.utc)
        stats = indexer.index_directory(input)
        end_time = datetime.now(timezone.utc)

        indexer.cleanup()

        duration = (end_time - start_time).total_seconds()

        logger.info("=" * 60)
        logger.info("Indexing completed successfully")
        logger.info(f"Duration: {duration:.2f} seconds")
        logger.info(f"Total files found: {stats['total_files']}")
        logger.info(f"Files processed: {stats['processed_files']}")
        logger.info(f"Files with errors: {stats['error_files']}")
        logger.info(f"Total faces detected: {stats['total_faces']}")
        logger.info("=" * 60)

    except Exception as e:
        logger.error(f"Indexing failed: {e}", exc_info=True)
        raise click.ClickException(f"Indexing failed: {e}")


if __name__ == "__main__":
    index_tcf()
