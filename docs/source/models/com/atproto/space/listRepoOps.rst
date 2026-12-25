com.atproto.space.listRepoOps
=============================

List operations on a space repo after a given revision. Used for incremental sync. Hosts may truncate the log, so use getRepo for a full sync. Responses are authenticated with a MAC. Requires auth as the repo's account or with a space credential; implemented by PDS.

.. automodule:: atproto_client.models.com.atproto.space.list_repo_ops
   :members:
   :show-inheritance:
   :undoc-members:

.. autopydantic_model:: atproto_client.models.com.atproto.space.list_repo_ops.ServerParams
   :members:
   :show-inheritance:
   :undoc-members:
