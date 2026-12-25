---
description: "Streams of events from a Python XRPC server: sequences, storage of events, cursors, and subscriptions over websockets."
---

# Events

A numbered log of events behind a subscription of your own: clients that reconnect continue where they stopped. See [Building a labeler](../guides/labelers.md), whose stream of labels is built on it.

```{eval-rst}
.. py:module:: atproto_server.events

.. autoclass:: EventLog
   :members:
   :show-inheritance:

.. autoclass:: AsyncEventLog
   :members:
   :show-inheritance:

.. autoclass:: EventStore
   :members:
   :show-inheritance:

.. autoclass:: AsyncEventStore
   :members:
   :show-inheritance:

.. autoclass:: MemoryEventStore
   :members:
   :show-inheritance:

.. autoclass:: SQLiteEventStore
   :members:
   :show-inheritance:

.. autoclass:: StoredEvent

.. py:type:: EventRange

   Numbers of the events in a store: ``first`` is the oldest that is kept, or ``last + 1`` if none is, and ``last`` the
   last that was given, or 0.
```
