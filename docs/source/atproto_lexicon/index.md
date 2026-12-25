---
description: "Reference of the lexicon tools for Python: parser, catalogs and stores of lexicons, and validation of AT Protocol data."
---

# Lexicon

A lexicon is the schema of an AT Protocol record, query, procedure or subscription: a JSON document describing what a `app.bsky.feed.post` contains or what `com.atproto.repo.createRecord` takes and returns. The format is the protocol's. See [atproto.com/specs/lexicon](https://atproto.com/specs/lexicon).

This package parses those documents into typed models, and checks data against them. It does not generate code.

## Parsing

[lexicon_parse_file](#atproto_lexicon.parser.lexicon_parse_file) reads one document, [lexicon_parse_dir](#atproto_lexicon.parser.lexicon_parse_dir) walks a tree of them:

```python
from atproto_lexicon.parser import lexicon_parse_dir, lexicon_parse_file

doc = lexicon_parse_file('lexicons/app/bsky/feed/post.json')
print(doc.id)  # app.bsky.feed.post
print(list(doc.defs))  # ['main', ...]

docs = lexicon_parse_dir('lexicons')
```

`lexicon_parse_dir` with no argument reads the lexicons vendored in this repository. Both accept `soft_fail=True`, which skips documents that do not parse instead of raising `LexiconParsingError`, which is useful when you point them at a directory you do not control.

A parsed document is a [LexiconDoc](#atproto_lexicon.models.LexiconDoc): `lexicon` (the format version), `id` (the NSID), `defs` (a mapping of definition name to definition), and optionally `description` and `revision`. Each definition is one of the `Lex*` models in [Models](models.rst): `LexRecord`, `LexXrpcQuery`, `LexXrpcProcedure`, `LexSubscription`, `LexObject`, and the primitives they are built from.

## Checking data

The generated models check data of the lexicons that they were generated from. [LexiconValidator](#atproto_lexicon.validator.LexiconValidator) does it for lexicons that you have only as documents:

```python
import json

from atproto_lexicon.parser import lexicon_parse
from atproto_lexicon.validator import LexiconValidator

with open('lexicons/com.example.note.json') as f:
    validator = LexiconValidator([lexicon_parse(json.load(f))])

validator.validate_record({'$type': 'com.example.note', 'text': 'Hello'})
```

It raises [LexiconValidationError](#atproto_lexicon.exceptions.LexiconValidationError) if the record does not match. [LexiconCatalog](#atproto_lexicon.catalog.LexiconCatalog) gets the lexicons from the network when it needs them, and keeps them in a [store](stores.rst).

Without a `store`, the catalog keeps lexicons in about 32 MiB of memory and drops the least recently used ones first. That is several times the size of all lexicons known in 2026. A store that you pass has only the limits that you give it.

## What consumes it

This is the front end of the SDK's code generator. `atproto_codegen` parses the lexicon tree with `lexicon_parse_dir` and emits everything under `atproto_client.models`, the namespace methods on the client, and the generated subscription clients. Every model you use in this SDK started as one of these documents.

That is also why you would use this package yourself: to generate the same bindings for a lexicon that is not Bluesky's. See [Custom lexicons](../cli/custom-lexicons.md).

```{eval-rst}
.. automodule:: atproto_lexicon
   :members:
   :undoc-members:
   :inherited-members:
```

## Submodules

```{toctree}
:maxdepth: 4

parser
models
validator
catalog
stores
method
```
