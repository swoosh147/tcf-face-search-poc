#!/usr/bin/env python
import click
import logging
from datetime import datetime, timezone

from app.services.attributes import AttributeEstimator


logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@click.command()
@click.option(
    "--person-id",
    type=int,
    default=None,
    help="Recalculate attributes for a specific person ID",
)
@click.option("--verbose", "-v", is_flag=True, help="Enable verbose logging")
def recalculate_attributes(person_id: int, verbose: bool):
    if verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    if person_id is not None:
        logger.info(f"Recalculating attributes for person ID: {person_id}")
    else:
        logger.info("Recalculating attributes for all persons")

    try:
        estimator = AttributeEstimator()

        start_time = datetime.now(timezone.utc)
        stats = estimator.update_person_attributes(person_id=person_id)
        end_time = datetime.now(timezone.utc)

        estimator.cleanup()

        duration = (end_time - start_time).total_seconds()

        logger.info("=" * 60)
        logger.info("Attribute recalculation completed successfully")
        logger.info(f"Duration: {duration:.2f} seconds")
        logger.info(f"Total persons: {stats['total_persons']}")
        logger.info(f"Updated: {stats['updated_persons']}")
        logger.info(f"Failed: {stats['failed_persons']}")
        logger.info("=" * 60)

    except Exception as e:
        logger.error(f"Attribute recalculation failed: {e}", exc_info=True)
        raise click.ClickException(f"Attribute recalculation failed: {e}")


if __name__ == "__main__":
    recalculate_attributes()
