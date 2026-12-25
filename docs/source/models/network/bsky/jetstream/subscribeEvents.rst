network.bsky.jetstream.subscribeEvents
======================================

Stream every archived and live Jetstream event in seq order, framed per the xrpc.v1.json subprotocol. The kinds, dids, and collections filters are independent predicates ANDed together; each is match-all when omitted. See the parameter and error descriptions for cursor, filtering, and compression semantics.

.. automodule:: atproto_client.models.network.bsky.jetstream.subscribe_events
   :members:
   :show-inheritance:
   :undoc-members:

.. autopydantic_model:: atproto_client.models.network.bsky.jetstream.subscribe_events.ServerParams
   :members:
   :show-inheritance:
   :undoc-members:
