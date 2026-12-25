import json
import typing as t
from pathlib import Path

import pytest
from atproto_lexicon.exceptions import LexiconValidationError
from atproto_lexicon.parser import lexicon_parse, lexicon_parse_dir
from atproto_lexicon.validator import LexiconValidator
from pydantic import ValidationError

# Ref: https://github.com/bluesky-social/indigo/tree/81de3b7efa82978951763d921afda38e98e3350f/atproto/lexicon/testdata
_LEXICON_TEST_FILES_DIR = Path(__file__).parent.parent.joinpath('interop-test-files', 'lexicon')


def _load_cases(filename: str) -> t.List[t.Any]:
    cases = json.loads(_LEXICON_TEST_FILES_DIR.joinpath(filename).read_text(encoding='utf-8'))
    return [pytest.param(case, id=case['name']) for case in cases]


@pytest.fixture(scope='module')
def validator() -> LexiconValidator:
    # the catalog refers to app.bsky lexicons and has its own copy of a bundled one
    documents = {document.id: document for document in lexicon_parse_dir(_LEXICON_TEST_FILES_DIR.joinpath('catalog'))}
    documents.update({document.id: document for document in lexicon_parse_dir()})
    return LexiconValidator(documents.values())


@pytest.mark.parametrize('case', _load_cases('lexicon-valid.json'))
def test_valid_lexicon(case: t.Dict[str, t.Any]) -> None:
    document = lexicon_parse(case['lexicon'])

    LexiconValidator([document])


@pytest.mark.parametrize('case', _load_cases('lexicon-invalid.json'))
def test_invalid_lexicon(case: t.Dict[str, t.Any]) -> None:
    with pytest.raises(ValidationError):
        lexicon_parse(case['lexicon'])


@pytest.mark.parametrize('case', _load_cases('record-data-valid.json'))
def test_valid_record(validator: LexiconValidator, case: t.Dict[str, t.Any]) -> None:
    validator.validate_record(case['data'], rkey=case['rkey'])


@pytest.mark.parametrize('case', _load_cases('record-data-invalid.json'))
def test_invalid_record(validator: LexiconValidator, case: t.Dict[str, t.Any]) -> None:
    with pytest.raises(LexiconValidationError):
        validator.validate_record(case['data'], rkey=case['rkey'])
