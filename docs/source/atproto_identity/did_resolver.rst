DID Resolver
============

.. automodule:: atproto_identity.did.resolver
   :members:
   :undoc-members:
   :inherited-members:

Base classes
------------

To resolve DIDs in a way of your own, derive from one of these and implement ``resolve_without_validation(did)``. It returns the DID document as a :obj:`dict`, or :obj:`None` if the DID does not exist.

.. automodule:: atproto_identity.did.resolvers.base_resolver
   :members: BaseResolver, AsyncBaseResolver
