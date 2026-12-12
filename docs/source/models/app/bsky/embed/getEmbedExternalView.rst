app.bsky.embed.getEmbedExternalView
===================================

Resolve one AT-URI record into the data needed to render an enhanced external embed. URL eligibility checks are not independent website confirmation. When validation passes, returns data, associatedRefs and associatedRecords, plus a legacy view for Standard.site records only. Failed validation returns validationErrors and, when available, unverifiedAssociatedRefs and unverifiedAssociatedRecords; no view or data is built. An empty response means no usable record URI was selected.

.. automodule:: atproto_client.models.app.bsky.embed.get_embed_external_view
   :members:
   :show-inheritance:
   :undoc-members:
