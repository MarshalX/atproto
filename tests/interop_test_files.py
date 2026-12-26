import os
from pathlib import Path

# Test data sourced directly from bluesky-social/atproto repo:
# https://github.com/bluesky-social/atproto/tree/main/interop-test-files/syntax
# The cid_syntax_*.txt and language_syntax_*.txt files are sourced from bluesky-social/atproto-interop-tests repo:
# https://github.com/bluesky-social/atproto-interop-tests/tree/main/syntax
# The spaceref_syntax_*.txt files are sourced from bluesky-social/indigo repo:
# https://github.com/bluesky-social/indigo/tree/c6fa5eee6ba5edfd8f07f6e99ae9b27f39071a65/atproto/syntax/testdata
INTEROP_TEST_FILES_DIR = Path(os.path.join(Path(__file__).parent, 'interop-test-files', 'syntax'))

# MST test data sourced from bluesky-social/atproto-interop-tests repo:
# https://github.com/bluesky-social/atproto-interop-tests/tree/6aefa11249f9d722cac5b5afd421ea62f350eabe/mst
MST_TEST_FILES_DIR = INTEROP_TEST_FILES_DIR.parent / 'mst'

# Commit proofs and firehose events sourced from bluesky-social/indigo repo:
# https://github.com/bluesky-social/indigo/tree/81de3b7efa82978951763d921afda38e98e3350f/atproto/repo/testdata
REPO_TEST_FILES_DIR = INTEROP_TEST_FILES_DIR.parent / 'repo'


def get_test_cases(filename: str) -> list[str]:
    """Get non-comment, non-empty lines from an interop test file.

    Important: Preserves whitespace in test cases. This is critical for
    format validators where leading/trailing/internal whitespace makes a
    value invalid. For example, ' 1985-04-12T23:20:50.123Z' (with leading space)
    should be invalid for datetime validation.

    Args:
        filename: Name of the test file to read from interop test files directory

    Returns:
        List of test cases with original whitespace preserved
    """
    return [
        line
        for line in INTEROP_TEST_FILES_DIR.joinpath(filename).read_text().splitlines()
        if line and not line.startswith('#')
    ]
