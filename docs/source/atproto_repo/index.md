---
description: "Reference of AT Protocol repositories in Python: records in a signed Merkle Search Tree, writes, commits, CAR export and verification."
---

# Repository

A repository holds all public records of an account in a signed Merkle tree. This package reads and writes repositories, and verifies what others send: record proofs, and the events of the firehose as Sync 1.1 defines them.

To create or read records of an account, you do not need it: see [Records and repositories](../guides/records-and-repos.md). To process records of the network, start with [Building an indexer](../guides/indexer.md), which uses this package.

## Write

```{eval-rst}
.. py:module:: atproto_repo

.. autoclass:: RepoWriter
   :members:
   :inherited-members:
   :show-inheritance:

.. autoclass:: CreateRecord
   :members:
   :inherited-members:
   :show-inheritance:

.. autoclass:: UpdateRecord
   :members:
   :inherited-members:
   :show-inheritance:

.. autoclass:: DeleteRecord
   :members:
   :inherited-members:
   :show-inheritance:

.. autoclass:: CommitDiff
   :members:
   :inherited-members:
   :show-inheritance:
```

```{eval-rst}
.. py:type:: Write

   :class:`CreateRecord`, :class:`UpdateRecord` or :class:`DeleteRecord`.
```

## Verify

```{eval-rst}
.. currentmodule:: atproto_repo

.. autoclass:: RecordProof
   :members:
   :inherited-members:
   :show-inheritance:

.. autoclass:: Verified
   :members:
   :inherited-members:
   :show-inheritance:

.. autofunction:: verify_record_proof

.. autofunction:: verify_commit

.. autofunction:: verify_sync
```

```{eval-rst}
.. py:type:: Policy

   ``'strict'`` or ``'lenient'``: whether a commit of an old server passes, which cannot be checked against the previous state.
```

## Structure

```{eval-rst}
.. currentmodule:: atproto_repo

.. autoclass:: RepoCommit
   :members:
   :inherited-members:
   :show-inheritance:

.. autoclass:: MutableTree
   :members:
   :inherited-members:
   :show-inheritance:
```

Exceptions are on [a page with those of all other packages](../exceptions.rst).

## Submodules

```{toctree}
:maxdepth: 4

sync
```
