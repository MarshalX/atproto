import typing as t

import pytest
from atproto_client import models as client_models
from atproto_client.models.base import ModelBase
from atproto_lexicon import models
from atproto_lexicon._data_model import check_data
from atproto_lexicon.exceptions import LexiconValidationError
from atproto_lexicon.parser import lexicon_parse_dir
from atproto_lexicon.validator import LexiconValidator
from pydantic import ValidationError

from tests.test_atproto_lexicon.samples import SampleFactory

_STRICT_CONTEXT = {'strict_lexicon': True, 'strict_string_format': True}
_SAMPLES_PER_DEFINITION = 30

_Validate = t.Callable[[t.Any], None]

_DOCUMENTS = lexicon_parse_dir()


@pytest.fixture(scope='module')
def validator() -> LexiconValidator:
    return LexiconValidator(_DOCUMENTS)


def _get_model(nsid: str, name: str) -> t.Type[ModelBase]:
    module_name = ''.join(segment[0].upper() + segment[1:] for segment in nsid.split('.'))
    model: t.Type[ModelBase] = getattr(getattr(client_models, module_name), name)
    return model


def _get_model_error(model: t.Type[ModelBase], sample: t.Any) -> t.Optional[str]:
    """Validate with the model. It leaves the rules of the data model itself to its caller."""
    try:
        check_data(sample)
        model.model_validate(sample, context=_STRICT_CONTEXT)
    except (LexiconValidationError, ValidationError) as e:
        return str(e)

    return None


def _get_validator_error(validate: _Validate, sample: t.Any) -> t.Optional[str]:
    try:
        validate(sample)
    except LexiconValidationError as e:
        return str(e)

    return None


def _find_disagreements(
    factory: SampleFactory, nsid: str, definition: models.LexBase, model_name: str, validate: _Validate
) -> t.List[str]:
    model = _get_model(nsid, model_name)

    disagreements = []
    for index in range(_SAMPLES_PER_DEFINITION):
        sample = factory.make(nsid, definition)
        if index % 2:
            sample = factory.break_one_value(sample)
        if isinstance(definition, models.LexRecord):
            # the validator finds the lexicon by $type, which a model fills in
            sample = {**(sample if isinstance(sample, dict) else {}), '$type': nsid}

        model_error, validator_error = _get_model_error(model, sample), _get_validator_error(validate, sample)
        if (model_error is None) != (validator_error is None):
            disagreements.append(f'{nsid} {model_name}: model {model_error}, validator {validator_error}')

    return disagreements


def test_records(validator: LexiconValidator) -> None:
    factory = SampleFactory(_DOCUMENTS, seed=1)
    disagreements: t.List[str] = []
    for document in _DOCUMENTS:
        main = document.defs.get('main')
        if isinstance(main, models.LexRecord):
            disagreements += _find_disagreements(factory, document.id, main, 'Record', validator.validate_record)

    assert disagreements == []


def test_inputs(validator: LexiconValidator) -> None:
    factory = SampleFactory(_DOCUMENTS, seed=2)
    disagreements: t.List[str] = []
    for document in _DOCUMENTS:
        main = document.defs.get('main')
        body = main.input if isinstance(main, models.LexXrpcProcedure) else None
        if body is None or not isinstance(body.schema_, models.LexObject):
            continue

        def validate(data: object, nsid: str = document.id) -> None:
            validator.validate_input(nsid, data)

        disagreements += _find_disagreements(factory, document.id, body.schema_, 'Data', validate)

    assert disagreements == []


def test_outputs(validator: LexiconValidator) -> None:
    factory = SampleFactory(_DOCUMENTS, seed=3)
    disagreements: t.List[str] = []
    for document in _DOCUMENTS:
        main = document.defs.get('main')
        body = main.output if isinstance(main, (models.LexXrpcQuery, models.LexXrpcProcedure)) else None
        if body is None or not isinstance(body.schema_, models.LexObject):
            continue

        def validate(data: object, nsid: str = document.id) -> None:
            validator.validate_output(nsid, data)

        disagreements += _find_disagreements(factory, document.id, body.schema_, 'Response', validate)

    assert disagreements == []
