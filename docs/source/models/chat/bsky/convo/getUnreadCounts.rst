chat.bsky.convo.getUnreadCounts
===============================

Returns unread conversation counts for conversations that are unlocked, not muted, split by convo status. Direct convos are excluded when a block relationship exists between the actor and the other member, or when the other member's account is deleted or deactivated. Group convos are considered unread if they have unread join request counts.

.. automodule:: atproto_client.models.chat.bsky.convo.get_unread_counts
   :members:
   :show-inheritance:
   :undoc-members:

.. autopydantic_model:: atproto_client.models.chat.bsky.convo.get_unread_counts.ServerParams
   :members:
   :show-inheritance:
   :undoc-members:
