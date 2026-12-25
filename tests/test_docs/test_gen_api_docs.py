import json
from pathlib import Path

import pytest

from docs import gen_api_docs


@pytest.mark.parametrize('description', ['.. include:: secret.txt', 'Text.\n\n.. include:: secret.txt'])
def test_description_cannot_add_a_directive(description: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    lexicon = {'defs': {'main': {'type': 'query', 'description': description}}}
    (tmp_path / 'com.example.getThing.json').write_text(json.dumps(lexicon))
    monkeypatch.setattr(gen_api_docs, '_LEXICONS_DIR', tmp_path)

    entry = gen_api_docs._read_lexicons()['com.example.get_thing']
    page = gen_api_docs._Page('models/com/example/getThing', 'com.example', entry.nsid, entry.description, 'code', [])

    assert 'include:: secret.txt' in gen_api_docs._render_page(page)
    for text in (gen_api_docs._render_page(page), gen_api_docs._render_cards([page])):
        assert not any(line.strip().startswith('.. include') for line in text.splitlines())
