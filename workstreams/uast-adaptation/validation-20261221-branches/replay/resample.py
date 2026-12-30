"""One extra seed from the same generator after freezing the final source."""
import variation

SEED = 20261222


def examples():
    previous = variation.SEED
    try:
        variation.SEED = SEED
        cases = list(variation.examples())
    finally:
        variation.SEED = previous
    for key,case in cases:
        yield key.replace('variation-', 'resample-'),case
