#!/usr/bin/env python
import click
import logging
from datetime import datetime, timezone

from app.config import similarity_threshold
from app.services.clustering import PersonClusterer


logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@click.command()
@click.option(
    "--threshold",
    type=float,
    default=None,
    help=f"Similarity threshold for clustering (default: {similarity_threshold})",
)
@click.option(
    "--no-clear",
    is_flag=True,
    help="Do not clear existing persons before clustering (adds new persons)",
)
@click.option("--verbose", "-v", is_flag=True, help="Enable verbose logging")
def cluster_persons(threshold: float, no_clear: bool, verbose: bool):
    if verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    if threshold is not None:
        logger.info(f"Using custom threshold: {threshold}")
    else:
        threshold = similarity_threshold
        logger.info(f"Using default threshold: {threshold}")

    logger.info(f"Clear existing persons: {not no_clear}")

    try:
        clusterer = PersonClusterer(threshold=threshold)

        start_time = datetime.now(timezone.utc)
        stats = clusterer.cluster_faces(clear_existing=not no_clear)
        end_time = datetime.now(timezone.utc)

        clusterer.cleanup()

        duration = (end_time - start_time).total_seconds()

        logger.info("=" * 60)
        logger.info("Person clustering completed successfully")
        logger.info(f"Duration: {duration:.2f} seconds")
        logger.info(f"Total faces processed: {stats['total_faces']}")
        logger.info(f"Persons created: {stats['persons_created']}")
        logger.info(f"Total person-face links: {stats['total_person_faces']}")
        logger.info(f"Total person-image links: {stats['total_person_images']}")
        logger.info("=" * 60)

    except Exception as e:
        logger.error(f"Clustering failed: {e}", exc_info=True)
        raise click.ClickException(f"Clustering failed: {e}")


if __name__ == "__main__":
    cluster_persons()
