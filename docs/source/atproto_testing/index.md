---
description: "Reference of atproto_testing: MemoryPds, a PDS in memory, and test clients for bots and XRPC servers in Python."
---

# Testing

Tests of servers and clients without a network. For a server of your own, see [Building a server](../guides/server.md#testing). For bots, scripts and consumers of a firehose, see [Testing without a network](../guides/testing.md).

## Servers

```{eval-rst}
.. py:module:: atproto_testing

.. autofunction:: test_client

.. autofunction:: subscribe

.. autofunction:: run_lifespans
```

## Accounts

```{eval-rst}
.. currentmodule:: atproto_testing

.. autoclass:: Identities
   :members:
   :inherited-members:
   :show-inheritance:

.. autoclass:: Identity
   :members:
   :inherited-members:
   :show-inheritance:
```

## PDS in memory

```{eval-rst}
.. currentmodule:: atproto_testing

.. autoclass:: MemoryPds
   :members:
   :inherited-members:
   :show-inheritance:

.. autoclass:: Account
   :members:
   :inherited-members:
   :show-inheritance:
```

## Fixtures for pytest

```{eval-rst}
.. automodule:: atproto_testing.fixtures
   :members:
```
