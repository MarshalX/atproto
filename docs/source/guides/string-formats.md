---
description: "Validate AT Protocol strings in Python: handles, DIDs, NSIDs, AT-URIs, CIDs, TIDs, record keys, datetimes and languages, and turn on strict validation of models."
seo_title: "Validate handles, DIDs, AT-URIs and TIDs in Python"
---

# String formats

The AT Protocol defines several string formats that are used throughout the protocol. This page describes these formats and how to validate them in your code.

## Overview

The SDK provides optional strict validation for AT Protocol string formats. By default, validation is disabled for performance reasons, but you can enable it when needed.

## Supported string formats

The SDK supports validation of the following string formats:

:::{attention}
These formats are a working empirical understanding of the required formats based on the following resources:

- [AT Protocol Lexicon](https://atproto.com/specs/lexicon)

- [AT Protocol Interoperability Test Files](https://github.com/bluesky-social/atproto-interop-tests/tree/main/syntax)

:::


### Handle
A handle must be a valid domain name (e.g., `user.bsky.social`):
- 2+ segments separated by dots
- ASCII alphanumeric characters and hyphens only
- 1-63 chars per segment
- Max 253 chars total
- Last segment cannot start with a digit

### DID (Decentralized Identifier)
A DID follows the pattern `did:method:identifier`:
- Method must be lowercase letters
- Identifier allows alphanumeric chars, dots, underscores, hyphens, and percent
- Max 2KB length
- No /?#[]@ characters allowed

### NSID (Namespaced Identifier)
An NSID must have:
- 3+ segments separated by dots
- Reversed domain name (lowercase alphanumeric + hyphen)
- Name segment (letters only)
- Max 317 chars total
- No segments ending in numbers (except for the final segment)
- No @_*#! special characters
- Max 63 chars per segment

Examples:
- `com.example.postV2` (valid)
- `com.example.fooBar.2` (invalid - final segment has a _leading_ number)

### AT-URI
An AT-URI must follow the pattern `at://authority/collection/record-key` or be a space URI:
- Starts with `at://`
- Contains handle or DID
- Optional /collection/record-key path
- Or a space reference, with an optional /did/collection/record-key path of a record in the space
- Max 8KB length
- No query parameters or fragments

### Space reference
A space reference must follow the pattern `at:space/did/space-type/space-key`:
- Starts with `at:space/`
- Contains a DID, never a handle
- Space type is an NSID
- Space key follows the record key rules
- No trailing slash, query parameters or fragments

### CID (Content Identifier)
Must be:
- 8-256 characters
- Alphanumeric characters, plus and equals signs only
- Not a CIDv0, which starts with `Qm`

### DateTime
Requirements:
- Must use uppercase T as time separator
- Must include seconds (HH:MM:SS)
- Must have timezone (Z or ±HH:MM)
- No -00:00 timezone allowed
- Valid fractional seconds format if used
- Maximum 64 characters
- Must be between the years 0000 and 9999 in UTC
- No whitespace allowed

### TID (Timestamp Identifiers)
Must be:
- Exactly 13 characters
- Only lowercase letters and numbers 2-7
- First byte's high bit (0x40) must be 0

### Record Key (rkey)
A record key must:
- Be 1-512 characters
- Contain only alphanumeric chars, dots, underscores, colons, tildes, or hyphens
- Not be "." or ".."

### URI
Requirements:
- Must have a scheme starting with a letter
- Must have authority (netloc) or path/query/fragment
- Max 8KB length
- No whitespace or control characters allowed

### Language
A BCP 47 language tag must be:
- A well-formed tag with a lowercase 2-3 letter language code
- Or a private-use tag, such as `x-private`, or a grandfathered one, such as `i-klingon`
- Without repeated variants and extensions

## Using validation in your code

There are two ways to enable validation:

1. Using `get_or_create` with `strict_string_format=True`:

```python
from atproto_client.models.utils import get_or_create
from atproto_client.models.string_formats import Handle
from pydantic import BaseModel


class MyModel(BaseModel):
    handle: Handle


data = {'handle': 'alice.bsky.social'}
model_instance = get_or_create(data, MyModel, strict_string_format=True)
```

2. Using Pydantic's validation context directly:

```python
from pydantic import BaseModel
from atproto_client.models.string_formats import Handle


class MyModel(BaseModel):
    handle: Handle


model_instance = MyModel.model_validate({'handle': 'alice.bsky.social'}, context={'strict_string_format': True})
```

When validation is disabled (the default), any string value will be accepted for any format. When enabled, the values must conform to the above validation rules, or else a `ValidationError` will be raised.

## A runnable version

```{literalinclude} ../../../examples/advanced_usage/validate_string_formats.py
:language: python
:caption: examples/advanced_usage/validate_string_formats.py
```

See also [Working with models](models.md) for `get_or_create` in general, and [Concepts](concepts.md) for what each of these identifiers is.
