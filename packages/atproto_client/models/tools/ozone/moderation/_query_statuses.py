#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method
from pydantic import Field

from atproto_client import models  # noqa: TC001
from atproto_client.models import base, string_formats
from atproto_client.models.tools.ozone.moderation.query_statuses import Response

__all__ = ['ErrorName', 'Main', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`tools.ozone.moderation.queryStatuses`."""

    age_assurance_state: t.Optional[t.Union[t.Literal['pending', 'assured', 'unknown', 'reset', 'blocked'], str]] = (
        None  #: If specified, only subjects with the given age assurance state will be returned.
    )
    appealed: t.Optional[bool] = None  #: Get subjects in unresolved appealed status.
    collections: te.Annotated[t.Optional[t.List[string_formats.Nsid]], Field(max_length=20)] = (
        None  #: If specified, subjects belonging to the given collections will be returned. When subjectType is set to 'account', this will be ignored.
    )
    comment: t.Optional[str] = None  #: Search subjects by keyword from comments.
    cursor: t.Optional[str] = None  #: Cursor.
    exclude_tags: t.Optional[t.List[str]] = None  #: Exclude tags.
    hosting_deleted_after: t.Optional[string_formats.DateTime] = (
        None  #: Search subjects where the associated record/account was deleted after a given timestamp.
    )
    hosting_deleted_before: t.Optional[string_formats.DateTime] = (
        None  #: Search subjects where the associated record/account was deleted before a given timestamp.
    )
    hosting_statuses: t.Optional[t.List[str]] = None  #: Search subjects by the status of the associated record/account.
    hosting_updated_after: t.Optional[string_formats.DateTime] = (
        None  #: Search subjects where the associated record/account was updated after a given timestamp.
    )
    hosting_updated_before: t.Optional[string_formats.DateTime] = (
        None  #: Search subjects where the associated record/account was updated before a given timestamp.
    )
    ignore_subjects: t.Optional[t.List[string_formats.Uri]] = None  #: Ignore subjects.
    include_all_user_records: t.Optional[bool] = (
        None  #: All subjects, or subjects from given 'collections' param, belonging to the account specified in the 'subject' param will be returned.
    )
    include_muted: t.Optional[bool] = (
        None  #: By default, we don't include muted subjects in the results. Set this to true to include them.
    )
    last_reviewed_by: t.Optional[string_formats.Did] = (
        None  #: Get all subject statuses that were reviewed by a specific moderator.
    )
    limit: int = Field(default=50, ge=1, le=100)  #: Limit.
    min_priority_score: te.Annotated[t.Optional[int], Field(ge=0, le=100)] = (
        None  #: If specified, only subjects that have priority score value above the given value will be returned.
    )
    min_strike_count: te.Annotated[t.Optional[int], Field(ge=1)] = (
        None  #: If specified, only subjects that belong to an account that has at least this many active strikes will be returned.
    )
    only_muted: t.Optional[bool] = None  #: When set to true, only muted subjects and reporters will be returned.
    queue_count: t.Optional[int] = (
        None  #: Number of queues being used by moderators. Subjects will be split among all queues.
    )
    queue_index: t.Optional[int] = (
        None  #: Index of the queue to fetch subjects from. Works only when queueCount value is specified.
    )
    queue_seed: t.Optional[str] = None  #: A seeder to shuffle/balance the queue items.
    reported_after: t.Optional[string_formats.DateTime] = None  #: Search subjects reported after a given timestamp.
    reported_before: t.Optional[string_formats.DateTime] = None  #: Search subjects reported before a given timestamp.
    review_state: t.Optional[
        t.Union[
            'models.ToolsOzoneModerationDefs.ReviewOpen',
            'models.ToolsOzoneModerationDefs.ReviewClosed',
            'models.ToolsOzoneModerationDefs.ReviewEscalated',
            'models.ToolsOzoneModerationDefs.ReviewNone',
            str,
        ]
    ] = None  #: Specify when fetching subjects in a certain state.
    reviewed_after: t.Optional[string_formats.DateTime] = None  #: Search subjects reviewed after a given timestamp.
    reviewed_before: t.Optional[string_formats.DateTime] = None  #: Search subjects reviewed before a given timestamp.
    sort_direction: t.Literal['asc', 'desc'] = 'desc'  #: Sort direction.
    sort_field: t.Literal[
        'lastReviewedAt', 'lastReportedAt', 'priorityScore', 'reportedRecordsCount', 'takendownRecordsCount'
    ] = 'lastReportedAt'  #: The reportedRecordsCount and takendownRecordsCount values are deprecated and use lastReportedAt instead.
    subject: t.Optional[string_formats.Uri] = None  #: The subject to get the status for.
    subject_type: t.Optional[t.Union[t.Literal['account', 'record', 'conversation'], str]] = (
        None  #: If specified, subjects of the given type (account, record, or conversation) will be returned. When this is set to 'account' the 'collections' parameter will be ignored. When includeAllUserRecords or subject is set, this will be ignored.
    )
    tags: te.Annotated[t.Optional[t.List[str]], Field(max_length=25)] = (
        None  #: Tags. Items in this array are applied with OR filters. To apply AND filter, put all tags in the same string and separate using && characters.
    )
    takendown: t.Optional[bool] = None  #: Get subjects that were taken down.


ErrorName: te.TypeAlias = te.Never


Main: te.Final['method.Query[ServerParams, Response]'] = method.Query(
    nsid='tools.ozone.moderation.queryStatuses',
    params=ServerParams,
    output_ref=Response,
    output_encoding='application/json',
)
