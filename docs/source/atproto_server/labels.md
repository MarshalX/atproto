---
description: "Reference of the labeler tools for Python: signing, storing, serving and streaming AT Protocol labels."
---

# Labels

Routers that sign, store and serve labels, and receive reports. See [Building a labeler](../guides/labelers.md).

```{eval-rst}
.. py:module:: atproto_server.labels

.. autoclass:: Labeler
   :members:
   :show-inheritance:

.. autoclass:: AsyncLabeler
   :members:
   :show-inheritance:

.. autoclass:: LabelerAuth
   :members:
   :show-inheritance:

.. autoclass:: AsyncLabelerAuth
   :members:
   :show-inheritance:

.. autoclass:: LabelStore
   :members:
   :show-inheritance:

.. autoclass:: AsyncLabelStore
   :members:
   :show-inheritance:

.. autoclass:: MemoryLabelStore
   :members:
   :show-inheritance:

.. autoclass:: SQLiteLabelStore
   :members:
   :show-inheritance:

.. autoclass:: StoredLabel

.. py:type:: AnyLabelStore

   :class:`LabelStore` or :class:`AsyncLabelStore`.
```

## Signatures

```{eval-rst}
.. autofunction:: atproto_server.labels.sign_label

.. autofunction:: atproto_server.labels.verify_label
```
