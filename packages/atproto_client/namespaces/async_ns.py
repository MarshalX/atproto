#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

from atproto_client import models
from atproto_client.models.utils import get_or_create, get_response_model
from atproto_client.namespaces.base import AsyncNamespaceBase, AsyncRecordBase

if t.TYPE_CHECKING:
    from atproto_client.namespaces.base import AsyncXrpcClient


class AppNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.bsky = AppBskyNamespace(self._client)


class AppBskyNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.actor = AppBskyActorNamespace(self._client)
        self.ageassurance = AppBskyAgeassuranceNamespace(self._client)
        self.bookmark = AppBskyBookmarkNamespace(self._client)
        self.contact = AppBskyContactNamespace(self._client)
        self.draft = AppBskyDraftNamespace(self._client)
        self.embed = AppBskyEmbedNamespace(self._client)
        self.feed = AppBskyFeedNamespace(self._client)
        self.graph = AppBskyGraphNamespace(self._client)
        self.labeler = AppBskyLabelerNamespace(self._client)
        self.notification = AppBskyNotificationNamespace(self._client)
        self.unspecced = AppBskyUnspeccedNamespace(self._client)
        self.video = AppBskyVideoNamespace(self._client)


class AppBskyActorContentvisibilitydeclarationRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.AppBskyActorContentVisibilityDeclaration.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyActorContentVisibilityDeclaration.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='app.bsky.actor.contentVisibilityDeclaration', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.AppBskyActorContentVisibilityDeclaration.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.AppBskyActorContentVisibilityDeclaration.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyActorContentVisibilityDeclaration.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyActorContentVisibilityDeclaration.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='app.bsky.actor.contentVisibilityDeclaration',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.AppBskyActorContentVisibilityDeclaration.ListRecordsResponse(
            records={
                record.uri: t.cast('models.AppBskyActorContentVisibilityDeclaration.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.AppBskyActorContentVisibilityDeclaration.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.AppBskyActorContentVisibilityDeclaration.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyActorContentVisibilityDeclaration.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='app.bsky.actor.contentVisibilityDeclaration',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.AppBskyActorContentVisibilityDeclaration.CreateRecordResponse(
            uri=response_model.uri, cid=response_model.cid
        )

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='app.bsky.actor.contentVisibilityDeclaration',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class AppBskyActorLinkRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.AppBskyActorLink.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyActorLink.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='app.bsky.actor.link', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.AppBskyActorLink.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.AppBskyActorLink.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyActorLink.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyActorLink.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='app.bsky.actor.link',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.AppBskyActorLink.ListRecordsResponse(
            records={
                record.uri: t.cast('models.AppBskyActorLink.Record', record.value) for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.AppBskyActorLink.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.AppBskyActorLink.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyActorLink.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='app.bsky.actor.link',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.AppBskyActorLink.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='app.bsky.actor.link',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class AppBskyActorProfileRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.AppBskyActorProfile.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyActorProfile.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='app.bsky.actor.profile', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.AppBskyActorProfile.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.AppBskyActorProfile.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyActorProfile.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyActorProfile.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='app.bsky.actor.profile',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.AppBskyActorProfile.ListRecordsResponse(
            records={
                record.uri: t.cast('models.AppBskyActorProfile.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.AppBskyActorProfile.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.AppBskyActorProfile.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyActorProfile.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='app.bsky.actor.profile',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.AppBskyActorProfile.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='app.bsky.actor.profile',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class AppBskyActorStatusRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.AppBskyActorStatus.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyActorStatus.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='app.bsky.actor.status', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.AppBskyActorStatus.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.AppBskyActorStatus.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyActorStatus.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyActorStatus.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='app.bsky.actor.status',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.AppBskyActorStatus.ListRecordsResponse(
            records={
                record.uri: t.cast('models.AppBskyActorStatus.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.AppBskyActorStatus.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.AppBskyActorStatus.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyActorStatus.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='app.bsky.actor.status',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.AppBskyActorStatus.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='app.bsky.actor.status',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class AppBskyActorNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.contentVisibilityDeclaration = AppBskyActorContentvisibilitydeclarationRecord(self._client)
        self.link = AppBskyActorLinkRecord(self._client)
        self.profile = AppBskyActorProfileRecord(self._client)
        self.status = AppBskyActorStatusRecord(self._client)

    async def get_preferences(
        self,
        params: t.Optional[
            t.Union[models.AppBskyActorGetPreferences.Params, models.AppBskyActorGetPreferences.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyActorGetPreferences.Response':
        """Get private preferences attached to the current account. Expected use is synchronization between multiple devices, and import/export during account migration. Requires auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyActorGetPreferences.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyActorGetPreferences.Params)
        response = await self._client.invoke_query(
            'app.bsky.actor.getPreferences', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyActorGetPreferences.Response)

    async def get_profile(
        self,
        params: t.Union[models.AppBskyActorGetProfile.Params, models.AppBskyActorGetProfile.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyActorDefs.ProfileViewDetailed':
        """Get detailed profile view of an actor. Does not require auth, but contains relevant metadata with auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyActorDefs.ProfileViewDetailed`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyActorGetProfile.Params)
        response = await self._client.invoke_query(
            'app.bsky.actor.getProfile', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyActorDefs.ProfileViewDetailed)

    async def get_profiles(
        self,
        params: t.Union[models.AppBskyActorGetProfiles.Params, models.AppBskyActorGetProfiles.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyActorGetProfiles.Response':
        """Get detailed profile views of multiple actors.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyActorGetProfiles.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyActorGetProfiles.Params)
        response = await self._client.invoke_query(
            'app.bsky.actor.getProfiles', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyActorGetProfiles.Response)

    async def get_suggestions(
        self,
        params: t.Optional[
            t.Union[models.AppBskyActorGetSuggestions.Params, models.AppBskyActorGetSuggestions.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyActorGetSuggestions.Response':
        """Get a list of suggested actors. Expected use is discovery of accounts to follow during new account onboarding.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyActorGetSuggestions.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyActorGetSuggestions.Params)
        response = await self._client.invoke_query(
            'app.bsky.actor.getSuggestions', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyActorGetSuggestions.Response)

    async def put_preferences(
        self,
        data: t.Union[models.AppBskyActorPutPreferences.Data, models.AppBskyActorPutPreferences.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Set the private preferences attached to the account.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyActorPutPreferences.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.actor.putPreferences', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def search_actors(
        self,
        params: t.Optional[
            t.Union[models.AppBskyActorSearchActors.Params, models.AppBskyActorSearchActors.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyActorSearchActors.Response':
        """Find actors (profiles) matching search criteria. Does not require auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyActorSearchActors.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyActorSearchActors.Params)
        response = await self._client.invoke_query(
            'app.bsky.actor.searchActors', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyActorSearchActors.Response)

    async def search_actors_typeahead(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyActorSearchActorsTypeahead.Params, models.AppBskyActorSearchActorsTypeahead.ParamsDict
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyActorSearchActorsTypeahead.Response':
        """Find actor suggestions for a prefix search term. Expected use is for auto-completion during text field entry. Does not require auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyActorSearchActorsTypeahead.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyActorSearchActorsTypeahead.Params)
        response = await self._client.invoke_query(
            'app.bsky.actor.searchActorsTypeahead', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyActorSearchActorsTypeahead.Response)


class AppBskyAgeassuranceNamespace(AsyncNamespaceBase):
    async def begin(
        self,
        data: t.Union[models.AppBskyAgeassuranceBegin.Data, models.AppBskyAgeassuranceBegin.DataDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyAgeassuranceDefs.State':
        """Initiate Age Assurance for an account.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyAgeassuranceDefs.State`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyAgeassuranceBegin.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.ageassurance.begin',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyAgeassuranceDefs.State)

    async def get_config(self, **kwargs: t.Any) -> 'models.AppBskyAgeassuranceDefs.Config':
        """Returns Age Assurance configuration for use on the client.

        Args:
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyAgeassuranceDefs.Config`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_query(
            'app.bsky.ageassurance.getConfig', output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyAgeassuranceDefs.Config)

    async def get_state(
        self,
        params: t.Union[models.AppBskyAgeassuranceGetState.Params, models.AppBskyAgeassuranceGetState.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyAgeassuranceGetState.Response':
        """Returns server-computed Age Assurance state, if available, and any additional metadata needed to compute Age Assurance state client-side.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyAgeassuranceGetState.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyAgeassuranceGetState.Params)
        response = await self._client.invoke_query(
            'app.bsky.ageassurance.getState', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyAgeassuranceGetState.Response)


class AppBskyBookmarkNamespace(AsyncNamespaceBase):
    async def create_bookmark(
        self,
        data: t.Union[models.AppBskyBookmarkCreateBookmark.Data, models.AppBskyBookmarkCreateBookmark.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Creates a private bookmark for the specified record. Currently, only `app.bsky.feed.post` records are supported. Requires authentication.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyBookmarkCreateBookmark.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.bookmark.createBookmark', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def delete_bookmark(
        self,
        data: t.Union[models.AppBskyBookmarkDeleteBookmark.Data, models.AppBskyBookmarkDeleteBookmark.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Deletes a private bookmark for the specified record. Currently, only `app.bsky.feed.post` records are supported. Requires authentication.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyBookmarkDeleteBookmark.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.bookmark.deleteBookmark', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def get_bookmarks(
        self,
        params: t.Optional[
            t.Union[models.AppBskyBookmarkGetBookmarks.Params, models.AppBskyBookmarkGetBookmarks.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyBookmarkGetBookmarks.Response':
        """Gets views of records bookmarked by the authenticated user. Requires authentication.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyBookmarkGetBookmarks.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyBookmarkGetBookmarks.Params)
        response = await self._client.invoke_query(
            'app.bsky.bookmark.getBookmarks', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyBookmarkGetBookmarks.Response)


class AppBskyContactNamespace(AsyncNamespaceBase):
    async def dismiss_match(
        self,
        data: t.Union[models.AppBskyContactDismissMatch.Data, models.AppBskyContactDismissMatch.DataDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyContactDismissMatch.Response':
        """Removes a match that was found via contact import. It shouldn't appear again if the same contact is re-imported. Requires authentication.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyContactDismissMatch.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyContactDismissMatch.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.contact.dismissMatch',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyContactDismissMatch.Response)

    async def get_matches(
        self,
        params: t.Optional[
            t.Union[models.AppBskyContactGetMatches.Params, models.AppBskyContactGetMatches.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyContactGetMatches.Response':
        """Returns the matched contacts (contacts that were mutually imported). Excludes dismissed matches. Requires authentication.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyContactGetMatches.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyContactGetMatches.Params)
        response = await self._client.invoke_query(
            'app.bsky.contact.getMatches', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyContactGetMatches.Response)

    async def get_sync_status(
        self,
        params: t.Optional[
            t.Union[models.AppBskyContactGetSyncStatus.Params, models.AppBskyContactGetSyncStatus.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyContactGetSyncStatus.Response':
        """Gets the user's current contact import status. Requires authentication.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyContactGetSyncStatus.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyContactGetSyncStatus.Params)
        response = await self._client.invoke_query(
            'app.bsky.contact.getSyncStatus', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyContactGetSyncStatus.Response)

    async def import_contacts(
        self,
        data: t.Union[models.AppBskyContactImportContacts.Data, models.AppBskyContactImportContacts.DataDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyContactImportContacts.Response':
        """Import contacts for securely matching with other users. This follows the protocol explained in https://docs.bsky.app/blog/contact-import-rfc. Requires authentication.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyContactImportContacts.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyContactImportContacts.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.contact.importContacts',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyContactImportContacts.Response)

    async def remove_data(
        self,
        data: t.Optional[
            t.Union[models.AppBskyContactRemoveData.Data, models.AppBskyContactRemoveData.DataDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyContactRemoveData.Response':
        """Removes all stored hashes used for contact matching, existing matches, and sync status. Requires authentication.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyContactRemoveData.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyContactRemoveData.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.contact.removeData',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyContactRemoveData.Response)

    async def send_notification(
        self,
        data: t.Union[models.AppBskyContactSendNotification.Data, models.AppBskyContactSendNotification.DataDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyContactSendNotification.Response':
        """[DEPRECATION NOTICE: This has been deprecated, use internal.bsky.contact.sendNotification instead] System endpoint to send notifications related to contact imports. Requires internal service authentication.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyContactSendNotification.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyContactSendNotification.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.contact.sendNotification',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyContactSendNotification.Response)

    async def start_phone_verification(
        self,
        data: t.Union[
            models.AppBskyContactStartPhoneVerification.Data, models.AppBskyContactStartPhoneVerification.DataDict
        ],
        **kwargs: t.Any,
    ) -> 'models.AppBskyContactStartPhoneVerification.Response':
        """Starts a phone verification flow. The phone passed will receive a code via SMS that should be passed to `app.bsky.contact.verifyPhone`. Requires authentication.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyContactStartPhoneVerification.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyContactStartPhoneVerification.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.contact.startPhoneVerification',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyContactStartPhoneVerification.Response)

    async def verify_phone(
        self,
        data: t.Union[models.AppBskyContactVerifyPhone.Data, models.AppBskyContactVerifyPhone.DataDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyContactVerifyPhone.Response':
        """Verifies control over a phone number with a code received via SMS and starts a contact import session. Requires authentication.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyContactVerifyPhone.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyContactVerifyPhone.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.contact.verifyPhone',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyContactVerifyPhone.Response)


class AppBskyDraftNamespace(AsyncNamespaceBase):
    async def create_draft(
        self,
        data: t.Union[models.AppBskyDraftCreateDraft.Data, models.AppBskyDraftCreateDraft.DataDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyDraftCreateDraft.Response':
        """Inserts a draft using private storage (stash). An upper limit of drafts might be enforced. Requires authentication.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyDraftCreateDraft.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyDraftCreateDraft.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.draft.createDraft',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyDraftCreateDraft.Response)

    async def delete_draft(
        self,
        data: t.Union[models.AppBskyDraftDeleteDraft.Data, models.AppBskyDraftDeleteDraft.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Deletes a draft by ID. Requires authentication.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyDraftDeleteDraft.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.draft.deleteDraft', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def get_drafts(
        self,
        params: t.Optional[
            t.Union[models.AppBskyDraftGetDrafts.Params, models.AppBskyDraftGetDrafts.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyDraftGetDrafts.Response':
        """Gets views of user drafts. Requires authentication.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyDraftGetDrafts.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyDraftGetDrafts.Params)
        response = await self._client.invoke_query(
            'app.bsky.draft.getDrafts', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyDraftGetDrafts.Response)

    async def update_draft(
        self,
        data: t.Union[models.AppBskyDraftUpdateDraft.Data, models.AppBskyDraftUpdateDraft.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Updates a draft using private storage (stash). If the draft ID points to a non-existing ID, the update will be silently ignored. This is done because updates don't enforce draft limit, so it accepts all writes, but will ignore invalid ones. Requires authentication.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyDraftUpdateDraft.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.draft.updateDraft', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class AppBskyEmbedNamespace(AsyncNamespaceBase):
    async def get_embed_external_view(
        self,
        params: t.Union[
            models.AppBskyEmbedGetEmbedExternalView.Params, models.AppBskyEmbedGetEmbedExternalView.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.AppBskyEmbedGetEmbedExternalView.Response':
        """Resolve one AT-URI record into the data needed to render an enhanced external embed. URL eligibility checks are not independent website confirmation. When validation passes, returns data, associatedRefs and associatedRecords, plus a legacy view for Standard.site records only. Failed validation returns validationErrors and, when available, unverifiedAssociatedRefs and unverifiedAssociatedRecords; no view or data is built. An empty response means no usable record URI was selected.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyEmbedGetEmbedExternalView.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyEmbedGetEmbedExternalView.Params)
        response = await self._client.invoke_query(
            'app.bsky.embed.getEmbedExternalView', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyEmbedGetEmbedExternalView.Response)


class AppBskyFeedGeneratorRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.AppBskyFeedGenerator.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedGenerator.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='app.bsky.feed.generator', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.AppBskyFeedGenerator.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.AppBskyFeedGenerator.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedGenerator.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedGenerator.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='app.bsky.feed.generator',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.AppBskyFeedGenerator.ListRecordsResponse(
            records={
                record.uri: t.cast('models.AppBskyFeedGenerator.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.AppBskyFeedGenerator.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedGenerator.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedGenerator.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='app.bsky.feed.generator',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.AppBskyFeedGenerator.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='app.bsky.feed.generator',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class AppBskyFeedLikeRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.AppBskyFeedLike.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedLike.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='app.bsky.feed.like', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.AppBskyFeedLike.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.AppBskyFeedLike.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedLike.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedLike.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='app.bsky.feed.like',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.AppBskyFeedLike.ListRecordsResponse(
            records={
                record.uri: t.cast('models.AppBskyFeedLike.Record', record.value) for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.AppBskyFeedLike.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedLike.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedLike.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='app.bsky.feed.like',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.AppBskyFeedLike.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='app.bsky.feed.like',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class AppBskyFeedPostRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.AppBskyFeedPost.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedPost.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='app.bsky.feed.post', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.AppBskyFeedPost.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.AppBskyFeedPost.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedPost.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedPost.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='app.bsky.feed.post',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.AppBskyFeedPost.ListRecordsResponse(
            records={
                record.uri: t.cast('models.AppBskyFeedPost.Record', record.value) for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.AppBskyFeedPost.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedPost.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedPost.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='app.bsky.feed.post',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.AppBskyFeedPost.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='app.bsky.feed.post',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class AppBskyFeedPostgateRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.AppBskyFeedPostgate.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedPostgate.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='app.bsky.feed.postgate', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.AppBskyFeedPostgate.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.AppBskyFeedPostgate.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedPostgate.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedPostgate.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='app.bsky.feed.postgate',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.AppBskyFeedPostgate.ListRecordsResponse(
            records={
                record.uri: t.cast('models.AppBskyFeedPostgate.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.AppBskyFeedPostgate.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedPostgate.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedPostgate.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='app.bsky.feed.postgate',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.AppBskyFeedPostgate.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='app.bsky.feed.postgate',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class AppBskyFeedRepostRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.AppBskyFeedRepost.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedRepost.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='app.bsky.feed.repost', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.AppBskyFeedRepost.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.AppBskyFeedRepost.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedRepost.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedRepost.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='app.bsky.feed.repost',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.AppBskyFeedRepost.ListRecordsResponse(
            records={
                record.uri: t.cast('models.AppBskyFeedRepost.Record', record.value) for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.AppBskyFeedRepost.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedRepost.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedRepost.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='app.bsky.feed.repost',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.AppBskyFeedRepost.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='app.bsky.feed.repost',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class AppBskyFeedThreadgateRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.AppBskyFeedThreadgate.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedThreadgate.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='app.bsky.feed.threadgate', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.AppBskyFeedThreadgate.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.AppBskyFeedThreadgate.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedThreadgate.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedThreadgate.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='app.bsky.feed.threadgate',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.AppBskyFeedThreadgate.ListRecordsResponse(
            records={
                record.uri: t.cast('models.AppBskyFeedThreadgate.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.AppBskyFeedThreadgate.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedThreadgate.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedThreadgate.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='app.bsky.feed.threadgate',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.AppBskyFeedThreadgate.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='app.bsky.feed.threadgate',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class AppBskyFeedNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.generator = AppBskyFeedGeneratorRecord(self._client)
        self.like = AppBskyFeedLikeRecord(self._client)
        self.post = AppBskyFeedPostRecord(self._client)
        self.postgate = AppBskyFeedPostgateRecord(self._client)
        self.repost = AppBskyFeedRepostRecord(self._client)
        self.threadgate = AppBskyFeedThreadgateRecord(self._client)

    async def describe_feed_generator(self, **kwargs: t.Any) -> 'models.AppBskyFeedDescribeFeedGenerator.Response':
        """Get information about a feed generator, including policies and offered feed URIs. Does not require auth; implemented by Feed Generator services (not App View).

        Args:
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedDescribeFeedGenerator.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_query(
            'app.bsky.feed.describeFeedGenerator', output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyFeedDescribeFeedGenerator.Response)

    async def get_actor_feeds(
        self,
        params: t.Union[models.AppBskyFeedGetActorFeeds.Params, models.AppBskyFeedGetActorFeeds.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedGetActorFeeds.Response':
        """Get a list of feeds (feed generator records) created by the actor (in the actor's repo).

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedGetActorFeeds.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyFeedGetActorFeeds.Params)
        response = await self._client.invoke_query(
            'app.bsky.feed.getActorFeeds', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyFeedGetActorFeeds.Response)

    async def get_actor_likes(
        self,
        params: t.Union[models.AppBskyFeedGetActorLikes.Params, models.AppBskyFeedGetActorLikes.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedGetActorLikes.Response':
        """Get a list of posts liked by an actor. Requires auth, actor must be the requesting account.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedGetActorLikes.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyFeedGetActorLikes.Params)
        response = await self._client.invoke_query(
            'app.bsky.feed.getActorLikes', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyFeedGetActorLikes.Response)

    async def get_author_feed(
        self,
        params: t.Union[models.AppBskyFeedGetAuthorFeed.Params, models.AppBskyFeedGetAuthorFeed.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedGetAuthorFeed.Response':
        """Get a view of an actor's 'author feed' (post and reposts by the author). Does not require auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedGetAuthorFeed.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyFeedGetAuthorFeed.Params)
        response = await self._client.invoke_query(
            'app.bsky.feed.getAuthorFeed', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyFeedGetAuthorFeed.Response)

    async def get_feed(
        self, params: t.Union[models.AppBskyFeedGetFeed.Params, models.AppBskyFeedGetFeed.ParamsDict], **kwargs: t.Any
    ) -> 'models.AppBskyFeedGetFeed.Response':
        """Get a hydrated feed from an actor's selected feed generator. Implemented by App View.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedGetFeed.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyFeedGetFeed.Params)
        response = await self._client.invoke_query(
            'app.bsky.feed.getFeed', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyFeedGetFeed.Response)

    async def get_feed_generator(
        self,
        params: t.Union[models.AppBskyFeedGetFeedGenerator.Params, models.AppBskyFeedGetFeedGenerator.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedGetFeedGenerator.Response':
        """Get information about a feed generator. Implemented by AppView.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedGetFeedGenerator.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyFeedGetFeedGenerator.Params)
        response = await self._client.invoke_query(
            'app.bsky.feed.getFeedGenerator', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyFeedGetFeedGenerator.Response)

    async def get_feed_generators(
        self,
        params: t.Union[models.AppBskyFeedGetFeedGenerators.Params, models.AppBskyFeedGetFeedGenerators.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedGetFeedGenerators.Response':
        """Get information about a list of feed generators.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedGetFeedGenerators.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyFeedGetFeedGenerators.Params)
        response = await self._client.invoke_query(
            'app.bsky.feed.getFeedGenerators', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyFeedGetFeedGenerators.Response)

    async def get_feed_skeleton(
        self,
        params: t.Union[models.AppBskyFeedGetFeedSkeleton.Params, models.AppBskyFeedGetFeedSkeleton.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedGetFeedSkeleton.Response':
        """Get a skeleton of a feed provided by a feed generator. Auth is optional, depending on provider requirements, and provides the DID of the requester. Implemented by Feed Generator Service.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedGetFeedSkeleton.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyFeedGetFeedSkeleton.Params)
        response = await self._client.invoke_query(
            'app.bsky.feed.getFeedSkeleton', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyFeedGetFeedSkeleton.Response)

    async def get_likes(
        self, params: t.Union[models.AppBskyFeedGetLikes.Params, models.AppBskyFeedGetLikes.ParamsDict], **kwargs: t.Any
    ) -> 'models.AppBskyFeedGetLikes.Response':
        """Get like records which reference a subject (by AT-URI and CID).

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedGetLikes.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyFeedGetLikes.Params)
        response = await self._client.invoke_query(
            'app.bsky.feed.getLikes', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyFeedGetLikes.Response)

    async def get_list_feed(
        self,
        params: t.Union[models.AppBskyFeedGetListFeed.Params, models.AppBskyFeedGetListFeed.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedGetListFeed.Response':
        """Get a feed of recent posts from a list (posts and reposts from any actors on the list). Does not require auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedGetListFeed.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyFeedGetListFeed.Params)
        response = await self._client.invoke_query(
            'app.bsky.feed.getListFeed', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyFeedGetListFeed.Response)

    async def get_post_thread(
        self,
        params: t.Union[models.AppBskyFeedGetPostThread.Params, models.AppBskyFeedGetPostThread.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedGetPostThread.Response':
        """Get posts in a thread. Does not require auth, but additional metadata and filtering will be applied for authed requests.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedGetPostThread.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyFeedGetPostThread.Params)
        response = await self._client.invoke_query(
            'app.bsky.feed.getPostThread', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyFeedGetPostThread.Response)

    async def get_post_versions(
        self,
        params: t.Union[models.AppBskyFeedGetPostVersions.Params, models.AppBskyFeedGetPostVersions.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedGetPostVersions.Response':
        """Get the version history of a post. Only versions the AppView accepted as valid edits are included.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedGetPostVersions.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyFeedGetPostVersions.Params)
        response = await self._client.invoke_query(
            'app.bsky.feed.getPostVersions', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyFeedGetPostVersions.Response)

    async def get_posts(
        self, params: t.Union[models.AppBskyFeedGetPosts.Params, models.AppBskyFeedGetPosts.ParamsDict], **kwargs: t.Any
    ) -> 'models.AppBskyFeedGetPosts.Response':
        """Gets post views for a specified list of posts (by AT-URI). This is sometimes referred to as 'hydrating' a 'feed skeleton'.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedGetPosts.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyFeedGetPosts.Params)
        response = await self._client.invoke_query(
            'app.bsky.feed.getPosts', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyFeedGetPosts.Response)

    async def get_quotes(
        self,
        params: t.Union[models.AppBskyFeedGetQuotes.Params, models.AppBskyFeedGetQuotes.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedGetQuotes.Response':
        """Get a list of quotes for a given post.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedGetQuotes.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyFeedGetQuotes.Params)
        response = await self._client.invoke_query(
            'app.bsky.feed.getQuotes', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyFeedGetQuotes.Response)

    async def get_reposted_by(
        self,
        params: t.Union[models.AppBskyFeedGetRepostedBy.Params, models.AppBskyFeedGetRepostedBy.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedGetRepostedBy.Response':
        """Get a list of reposts for a given post.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedGetRepostedBy.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyFeedGetRepostedBy.Params)
        response = await self._client.invoke_query(
            'app.bsky.feed.getRepostedBy', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyFeedGetRepostedBy.Response)

    async def get_suggested_feeds(
        self,
        params: t.Optional[
            t.Union[models.AppBskyFeedGetSuggestedFeeds.Params, models.AppBskyFeedGetSuggestedFeeds.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedGetSuggestedFeeds.Response':
        """Get a list of suggested feeds (feed generators) for the requesting account.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedGetSuggestedFeeds.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyFeedGetSuggestedFeeds.Params)
        response = await self._client.invoke_query(
            'app.bsky.feed.getSuggestedFeeds', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyFeedGetSuggestedFeeds.Response)

    async def get_timeline(
        self,
        params: t.Optional[
            t.Union[models.AppBskyFeedGetTimeline.Params, models.AppBskyFeedGetTimeline.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedGetTimeline.Response':
        """Get a view of the requesting account's home timeline. This is expected to be some form of reverse-chronological feed.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedGetTimeline.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyFeedGetTimeline.Params)
        response = await self._client.invoke_query(
            'app.bsky.feed.getTimeline', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyFeedGetTimeline.Response)

    async def search_posts(
        self,
        params: t.Union[models.AppBskyFeedSearchPosts.Params, models.AppBskyFeedSearchPosts.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedSearchPosts.Response':
        """Find posts matching search criteria, returning views of those posts. Note that this API endpoint may require authentication (eg, not public) for some service providers and implementations.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedSearchPosts.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyFeedSearchPosts.Params)
        response = await self._client.invoke_query(
            'app.bsky.feed.searchPosts', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyFeedSearchPosts.Response)

    async def search_posts_v2(
        self,
        params: t.Optional[
            t.Union[models.AppBskyFeedSearchPostsV2.Params, models.AppBskyFeedSearchPostsV2.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedSearchPostsV2.Response':
        """Find posts matching a search query or filters, returning search hits for matching post records.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedSearchPostsV2.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyFeedSearchPostsV2.Params)
        response = await self._client.invoke_query(
            'app.bsky.feed.searchPostsV2', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyFeedSearchPostsV2.Response)

    async def search_topics(
        self,
        params: t.Optional[
            t.Union[models.AppBskyFeedSearchTopics.Params, models.AppBskyFeedSearchTopics.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedSearchTopics.Response':
        """Find topic suggestions for a prefix search term. Expected use is for auto-completion during topic selection.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedSearchTopics.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyFeedSearchTopics.Params)
        response = await self._client.invoke_query(
            'app.bsky.feed.searchTopics', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyFeedSearchTopics.Response)

    async def send_interactions(
        self,
        data: t.Union[models.AppBskyFeedSendInteractions.Data, models.AppBskyFeedSendInteractions.DataDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyFeedSendInteractions.Response':
        """Send information about interactions with feed items back to the feed generator that served them.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyFeedSendInteractions.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyFeedSendInteractions.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.feed.sendInteractions',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyFeedSendInteractions.Response)


class AppBskyGraphBlockRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.AppBskyGraphBlock.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphBlock.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='app.bsky.graph.block', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.AppBskyGraphBlock.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.AppBskyGraphBlock.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphBlock.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphBlock.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='app.bsky.graph.block',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.AppBskyGraphBlock.ListRecordsResponse(
            records={
                record.uri: t.cast('models.AppBskyGraphBlock.Record', record.value) for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.AppBskyGraphBlock.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphBlock.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphBlock.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='app.bsky.graph.block',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.AppBskyGraphBlock.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='app.bsky.graph.block',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class AppBskyGraphFollowRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.AppBskyGraphFollow.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphFollow.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='app.bsky.graph.follow', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.AppBskyGraphFollow.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.AppBskyGraphFollow.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphFollow.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphFollow.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='app.bsky.graph.follow',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.AppBskyGraphFollow.ListRecordsResponse(
            records={
                record.uri: t.cast('models.AppBskyGraphFollow.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.AppBskyGraphFollow.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphFollow.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphFollow.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='app.bsky.graph.follow',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.AppBskyGraphFollow.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='app.bsky.graph.follow',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class AppBskyGraphListRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.AppBskyGraphList.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphList.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='app.bsky.graph.list', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.AppBskyGraphList.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.AppBskyGraphList.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphList.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphList.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='app.bsky.graph.list',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.AppBskyGraphList.ListRecordsResponse(
            records={
                record.uri: t.cast('models.AppBskyGraphList.Record', record.value) for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.AppBskyGraphList.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphList.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphList.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='app.bsky.graph.list',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.AppBskyGraphList.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='app.bsky.graph.list',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class AppBskyGraphListblockRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.AppBskyGraphListblock.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphListblock.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='app.bsky.graph.listblock', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.AppBskyGraphListblock.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.AppBskyGraphListblock.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphListblock.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphListblock.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='app.bsky.graph.listblock',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.AppBskyGraphListblock.ListRecordsResponse(
            records={
                record.uri: t.cast('models.AppBskyGraphListblock.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.AppBskyGraphListblock.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphListblock.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphListblock.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='app.bsky.graph.listblock',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.AppBskyGraphListblock.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='app.bsky.graph.listblock',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class AppBskyGraphListitemRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.AppBskyGraphListitem.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphListitem.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='app.bsky.graph.listitem', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.AppBskyGraphListitem.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.AppBskyGraphListitem.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphListitem.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphListitem.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='app.bsky.graph.listitem',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.AppBskyGraphListitem.ListRecordsResponse(
            records={
                record.uri: t.cast('models.AppBskyGraphListitem.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.AppBskyGraphListitem.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphListitem.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphListitem.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='app.bsky.graph.listitem',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.AppBskyGraphListitem.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='app.bsky.graph.listitem',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class AppBskyGraphReferencelistoptoutRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.AppBskyGraphReferencelistoptout.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphReferencelistoptout.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='app.bsky.graph.referencelistoptout', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.AppBskyGraphReferencelistoptout.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.AppBskyGraphReferencelistoptout.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphReferencelistoptout.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphReferencelistoptout.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='app.bsky.graph.referencelistoptout',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.AppBskyGraphReferencelistoptout.ListRecordsResponse(
            records={
                record.uri: t.cast('models.AppBskyGraphReferencelistoptout.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.AppBskyGraphReferencelistoptout.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphReferencelistoptout.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphReferencelistoptout.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='app.bsky.graph.referencelistoptout',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.AppBskyGraphReferencelistoptout.CreateRecordResponse(
            uri=response_model.uri, cid=response_model.cid
        )

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='app.bsky.graph.referencelistoptout',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class AppBskyGraphStarterpackRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.AppBskyGraphStarterpack.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphStarterpack.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='app.bsky.graph.starterpack', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.AppBskyGraphStarterpack.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.AppBskyGraphStarterpack.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphStarterpack.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphStarterpack.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='app.bsky.graph.starterpack',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.AppBskyGraphStarterpack.ListRecordsResponse(
            records={
                record.uri: t.cast('models.AppBskyGraphStarterpack.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.AppBskyGraphStarterpack.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphStarterpack.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphStarterpack.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='app.bsky.graph.starterpack',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.AppBskyGraphStarterpack.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='app.bsky.graph.starterpack',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class AppBskyGraphVerificationRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.AppBskyGraphVerification.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphVerification.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='app.bsky.graph.verification', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.AppBskyGraphVerification.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.AppBskyGraphVerification.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphVerification.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphVerification.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='app.bsky.graph.verification',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.AppBskyGraphVerification.ListRecordsResponse(
            records={
                record.uri: t.cast('models.AppBskyGraphVerification.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.AppBskyGraphVerification.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphVerification.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphVerification.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='app.bsky.graph.verification',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.AppBskyGraphVerification.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='app.bsky.graph.verification',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class AppBskyGraphNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.block = AppBskyGraphBlockRecord(self._client)
        self.follow = AppBskyGraphFollowRecord(self._client)
        self.list = AppBskyGraphListRecord(self._client)
        self.listblock = AppBskyGraphListblockRecord(self._client)
        self.listitem = AppBskyGraphListitemRecord(self._client)
        self.referencelistoptout = AppBskyGraphReferencelistoptoutRecord(self._client)
        self.starterpack = AppBskyGraphStarterpackRecord(self._client)
        self.verification = AppBskyGraphVerificationRecord(self._client)

    async def get_actor_starter_packs(
        self,
        params: t.Union[
            models.AppBskyGraphGetActorStarterPacks.Params, models.AppBskyGraphGetActorStarterPacks.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphGetActorStarterPacks.Response':
        """Get a list of starter packs created by the actor.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphGetActorStarterPacks.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyGraphGetActorStarterPacks.Params)
        response = await self._client.invoke_query(
            'app.bsky.graph.getActorStarterPacks', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyGraphGetActorStarterPacks.Response)

    async def get_blocks(
        self,
        params: t.Optional[
            t.Union[models.AppBskyGraphGetBlocks.Params, models.AppBskyGraphGetBlocks.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphGetBlocks.Response':
        """Enumerates which accounts the requesting account is currently blocking. Requires auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphGetBlocks.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyGraphGetBlocks.Params)
        response = await self._client.invoke_query(
            'app.bsky.graph.getBlocks', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyGraphGetBlocks.Response)

    async def get_followers(
        self,
        params: t.Union[models.AppBskyGraphGetFollowers.Params, models.AppBskyGraphGetFollowers.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphGetFollowers.Response':
        """Enumerates accounts which follow a specified account (actor).

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphGetFollowers.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyGraphGetFollowers.Params)
        response = await self._client.invoke_query(
            'app.bsky.graph.getFollowers', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyGraphGetFollowers.Response)

    async def get_follows(
        self,
        params: t.Union[models.AppBskyGraphGetFollows.Params, models.AppBskyGraphGetFollows.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphGetFollows.Response':
        """Enumerates accounts which a specified account (actor) follows.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphGetFollows.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyGraphGetFollows.Params)
        response = await self._client.invoke_query(
            'app.bsky.graph.getFollows', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyGraphGetFollows.Response)

    async def get_known_followers(
        self,
        params: t.Union[models.AppBskyGraphGetKnownFollowers.Params, models.AppBskyGraphGetKnownFollowers.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphGetKnownFollowers.Response':
        """Enumerates accounts which follow a specified account (actor) and are followed by the viewer.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphGetKnownFollowers.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyGraphGetKnownFollowers.Params)
        response = await self._client.invoke_query(
            'app.bsky.graph.getKnownFollowers', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyGraphGetKnownFollowers.Response)

    async def get_list(
        self, params: t.Union[models.AppBskyGraphGetList.Params, models.AppBskyGraphGetList.ParamsDict], **kwargs: t.Any
    ) -> 'models.AppBskyGraphGetList.Response':
        """Gets a 'view' (with additional context) of a specified list.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphGetList.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyGraphGetList.Params)
        response = await self._client.invoke_query(
            'app.bsky.graph.getList', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyGraphGetList.Response)

    async def get_list_blocks(
        self,
        params: t.Optional[
            t.Union[models.AppBskyGraphGetListBlocks.Params, models.AppBskyGraphGetListBlocks.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphGetListBlocks.Response':
        """Get mod lists that the requesting account (actor) is blocking. Requires auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphGetListBlocks.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyGraphGetListBlocks.Params)
        response = await self._client.invoke_query(
            'app.bsky.graph.getListBlocks', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyGraphGetListBlocks.Response)

    async def get_list_mutes(
        self,
        params: t.Optional[
            t.Union[models.AppBskyGraphGetListMutes.Params, models.AppBskyGraphGetListMutes.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphGetListMutes.Response':
        """Enumerates mod lists that the requesting account (actor) currently has muted. Requires auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphGetListMutes.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyGraphGetListMutes.Params)
        response = await self._client.invoke_query(
            'app.bsky.graph.getListMutes', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyGraphGetListMutes.Response)

    async def get_lists(
        self,
        params: t.Union[models.AppBskyGraphGetLists.Params, models.AppBskyGraphGetLists.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphGetLists.Response':
        """Enumerates the lists created by a specified account (actor).

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphGetLists.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyGraphGetLists.Params)
        response = await self._client.invoke_query(
            'app.bsky.graph.getLists', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyGraphGetLists.Response)

    async def get_lists_with_membership(
        self,
        params: t.Union[
            models.AppBskyGraphGetListsWithMembership.Params, models.AppBskyGraphGetListsWithMembership.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphGetListsWithMembership.Response':
        """Enumerates the lists created by the session user, and includes membership information about `actor` in those lists. Only supports curation and moderation lists (no reference lists, used in starter packs). Requires auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphGetListsWithMembership.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyGraphGetListsWithMembership.Params)
        response = await self._client.invoke_query(
            'app.bsky.graph.getListsWithMembership', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyGraphGetListsWithMembership.Response)

    async def get_mutes(
        self,
        params: t.Optional[t.Union[models.AppBskyGraphGetMutes.Params, models.AppBskyGraphGetMutes.ParamsDict]] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphGetMutes.Response':
        """Enumerates accounts that the requesting account (actor) currently has fully muted. Mutes scoped to specific kinds of content (only reposts, only quote posts) are not included. Responses may contain more items than the requested limit. Requires auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphGetMutes.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyGraphGetMutes.Params)
        response = await self._client.invoke_query(
            'app.bsky.graph.getMutes', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyGraphGetMutes.Response)

    async def get_relationships(
        self,
        params: t.Union[models.AppBskyGraphGetRelationships.Params, models.AppBskyGraphGetRelationships.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphGetRelationships.Response':
        """Enumerates public relationships between one account, and a list of other accounts. Does not require auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphGetRelationships.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyGraphGetRelationships.Params)
        response = await self._client.invoke_query(
            'app.bsky.graph.getRelationships', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyGraphGetRelationships.Response)

    async def get_starter_pack(
        self,
        params: t.Union[models.AppBskyGraphGetStarterPack.Params, models.AppBskyGraphGetStarterPack.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphGetStarterPack.Response':
        """Gets a view of a starter pack.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphGetStarterPack.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyGraphGetStarterPack.Params)
        response = await self._client.invoke_query(
            'app.bsky.graph.getStarterPack', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyGraphGetStarterPack.Response)

    async def get_starter_packs(
        self,
        params: t.Union[models.AppBskyGraphGetStarterPacks.Params, models.AppBskyGraphGetStarterPacks.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphGetStarterPacks.Response':
        """Get views for a list of starter packs.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphGetStarterPacks.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyGraphGetStarterPacks.Params)
        response = await self._client.invoke_query(
            'app.bsky.graph.getStarterPacks', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyGraphGetStarterPacks.Response)

    async def get_starter_packs_with_membership(
        self,
        params: t.Union[
            models.AppBskyGraphGetStarterPacksWithMembership.Params,
            models.AppBskyGraphGetStarterPacksWithMembership.ParamsDict,
        ],
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphGetStarterPacksWithMembership.Response':
        """Enumerates the starter packs created by the session user, and includes membership information about `actor` in those starter packs. Requires auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphGetStarterPacksWithMembership.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyGraphGetStarterPacksWithMembership.Params)
        response = await self._client.invoke_query(
            'app.bsky.graph.getStarterPacksWithMembership',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyGraphGetStarterPacksWithMembership.Response)

    async def get_suggested_follows_by_actor(
        self,
        params: t.Union[
            models.AppBskyGraphGetSuggestedFollowsByActor.Params,
            models.AppBskyGraphGetSuggestedFollowsByActor.ParamsDict,
        ],
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphGetSuggestedFollowsByActor.Response':
        """Enumerates follows similar to a given account (actor). Expected use is to recommend additional accounts immediately after following one account.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphGetSuggestedFollowsByActor.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyGraphGetSuggestedFollowsByActor.Params)
        response = await self._client.invoke_query(
            'app.bsky.graph.getSuggestedFollowsByActor',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyGraphGetSuggestedFollowsByActor.Response)

    async def mute_actor(
        self, data: t.Union[models.AppBskyGraphMuteActor.Data, models.AppBskyGraphMuteActor.DataDict], **kwargs: t.Any
    ) -> bool:
        """Creates a mute relationship for the specified account. If a mute already exists for the account, it is updated in place: the stored scope is replaced with the scope in this request. Mutes are private in Bluesky. Requires auth.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyGraphMuteActor.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.graph.muteActor', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def mute_actor_list(
        self,
        data: t.Union[models.AppBskyGraphMuteActorList.Data, models.AppBskyGraphMuteActorList.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Creates a mute relationship for the specified list of accounts. Mutes are private in Bluesky. Requires auth.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyGraphMuteActorList.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.graph.muteActorList', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def mute_thread(
        self, data: t.Union[models.AppBskyGraphMuteThread.Data, models.AppBskyGraphMuteThread.DataDict], **kwargs: t.Any
    ) -> bool:
        """Mutes a thread preventing notifications from the thread and any of its children. Mutes are private in Bluesky. Requires auth.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyGraphMuteThread.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.graph.muteThread', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def search_starter_packs(
        self,
        params: t.Union[models.AppBskyGraphSearchStarterPacks.Params, models.AppBskyGraphSearchStarterPacks.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphSearchStarterPacks.Response':
        """Find starter packs matching search criteria. Does not require auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphSearchStarterPacks.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyGraphSearchStarterPacks.Params)
        response = await self._client.invoke_query(
            'app.bsky.graph.searchStarterPacks', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyGraphSearchStarterPacks.Response)

    async def search_starter_packs_v2(
        self,
        params: t.Union[
            models.AppBskyGraphSearchStarterPacksV2.Params, models.AppBskyGraphSearchStarterPacksV2.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.AppBskyGraphSearchStarterPacksV2.Response':
        """Find starter packs matching search criteria. Does not require auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyGraphSearchStarterPacksV2.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyGraphSearchStarterPacksV2.Params)
        response = await self._client.invoke_query(
            'app.bsky.graph.searchStarterPacksV2', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyGraphSearchStarterPacksV2.Response)

    async def unmute_actor(
        self,
        data: t.Union[models.AppBskyGraphUnmuteActor.Data, models.AppBskyGraphUnmuteActor.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Unmutes the specified account. Requires auth.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyGraphUnmuteActor.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.graph.unmuteActor', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def unmute_actor_list(
        self,
        data: t.Union[models.AppBskyGraphUnmuteActorList.Data, models.AppBskyGraphUnmuteActorList.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Unmutes the specified list of accounts. Requires auth.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyGraphUnmuteActorList.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.graph.unmuteActorList', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def unmute_thread(
        self,
        data: t.Union[models.AppBskyGraphUnmuteThread.Data, models.AppBskyGraphUnmuteThread.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Unmutes the specified thread. Requires auth.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyGraphUnmuteThread.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.graph.unmuteThread', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class AppBskyLabelerServiceRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.AppBskyLabelerService.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyLabelerService.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='app.bsky.labeler.service', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.AppBskyLabelerService.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.AppBskyLabelerService.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyLabelerService.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyLabelerService.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='app.bsky.labeler.service',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.AppBskyLabelerService.ListRecordsResponse(
            records={
                record.uri: t.cast('models.AppBskyLabelerService.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.AppBskyLabelerService.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.AppBskyLabelerService.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyLabelerService.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='app.bsky.labeler.service',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.AppBskyLabelerService.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='app.bsky.labeler.service',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class AppBskyLabelerNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.service = AppBskyLabelerServiceRecord(self._client)

    async def get_services(
        self,
        params: t.Union[models.AppBskyLabelerGetServices.Params, models.AppBskyLabelerGetServices.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyLabelerGetServices.Response':
        """Get information about a list of labeler services.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyLabelerGetServices.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyLabelerGetServices.Params)
        response = await self._client.invoke_query(
            'app.bsky.labeler.getServices', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyLabelerGetServices.Response)


class AppBskyNotificationDeclarationRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.AppBskyNotificationDeclaration.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyNotificationDeclaration.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='app.bsky.notification.declaration', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.AppBskyNotificationDeclaration.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.AppBskyNotificationDeclaration.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyNotificationDeclaration.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyNotificationDeclaration.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='app.bsky.notification.declaration',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.AppBskyNotificationDeclaration.ListRecordsResponse(
            records={
                record.uri: t.cast('models.AppBskyNotificationDeclaration.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.AppBskyNotificationDeclaration.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.AppBskyNotificationDeclaration.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyNotificationDeclaration.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='app.bsky.notification.declaration',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.AppBskyNotificationDeclaration.CreateRecordResponse(
            uri=response_model.uri, cid=response_model.cid
        )

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='app.bsky.notification.declaration',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class AppBskyNotificationNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.declaration = AppBskyNotificationDeclarationRecord(self._client)

    async def get_grouped_notifications(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyNotificationGetGroupedNotifications.Params,
                models.AppBskyNotificationGetGroupedNotifications.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyNotificationGetGroupedNotifications.Response':
        """[UNSTABLE - DO NOT USE THIS ENDPOINT WHILE THIS NOTE IS HERE] Enumerate notifications for the requesting account, pre-grouped for rendering. Supersedes listNotifications. Requires auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyNotificationGetGroupedNotifications.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyNotificationGetGroupedNotifications.Params)
        response = await self._client.invoke_query(
            'app.bsky.notification.getGroupedNotifications',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyNotificationGetGroupedNotifications.Response)

    async def get_preferences(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyNotificationGetPreferences.Params, models.AppBskyNotificationGetPreferences.ParamsDict
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyNotificationGetPreferences.Response':
        """Get notification-related preferences for an account. Requires auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyNotificationGetPreferences.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyNotificationGetPreferences.Params)
        response = await self._client.invoke_query(
            'app.bsky.notification.getPreferences', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyNotificationGetPreferences.Response)

    async def get_unread_count(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyNotificationGetUnreadCount.Params, models.AppBskyNotificationGetUnreadCount.ParamsDict
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyNotificationGetUnreadCount.Response':
        """Count the number of unread notifications for the requesting account. Requires auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyNotificationGetUnreadCount.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyNotificationGetUnreadCount.Params)
        response = await self._client.invoke_query(
            'app.bsky.notification.getUnreadCount', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyNotificationGetUnreadCount.Response)

    async def list_activity_subscriptions(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyNotificationListActivitySubscriptions.Params,
                models.AppBskyNotificationListActivitySubscriptions.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyNotificationListActivitySubscriptions.Response':
        """Enumerate all accounts to which the requesting account is subscribed to receive notifications for. Requires auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyNotificationListActivitySubscriptions.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyNotificationListActivitySubscriptions.Params)
        response = await self._client.invoke_query(
            'app.bsky.notification.listActivitySubscriptions',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyNotificationListActivitySubscriptions.Response)

    async def list_notifications(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyNotificationListNotifications.Params,
                models.AppBskyNotificationListNotifications.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyNotificationListNotifications.Response':
        """Enumerate notifications for the requesting account. Requires auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyNotificationListNotifications.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyNotificationListNotifications.Params)
        response = await self._client.invoke_query(
            'app.bsky.notification.listNotifications', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyNotificationListNotifications.Response)

    async def put_activity_subscription(
        self,
        data: t.Union[
            models.AppBskyNotificationPutActivitySubscription.Data,
            models.AppBskyNotificationPutActivitySubscription.DataDict,
        ],
        **kwargs: t.Any,
    ) -> 'models.AppBskyNotificationPutActivitySubscription.Response':
        """Puts an activity subscription entry. The key should be omitted for creation and provided for updates. Requires auth.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyNotificationPutActivitySubscription.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyNotificationPutActivitySubscription.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.notification.putActivitySubscription',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyNotificationPutActivitySubscription.Response)

    async def put_preferences(
        self,
        data: t.Union[models.AppBskyNotificationPutPreferences.Data, models.AppBskyNotificationPutPreferences.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Set notification-related preferences for an account. Requires auth.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyNotificationPutPreferences.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.notification.putPreferences', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def put_preferences_v2(
        self,
        data: t.Optional[
            t.Union[
                models.AppBskyNotificationPutPreferencesV2.Data, models.AppBskyNotificationPutPreferencesV2.DataDict
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyNotificationPutPreferencesV2.Response':
        """Set notification-related preferences for an account. Requires auth.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyNotificationPutPreferencesV2.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyNotificationPutPreferencesV2.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.notification.putPreferencesV2',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyNotificationPutPreferencesV2.Response)

    async def register_push(
        self,
        data: t.Union[models.AppBskyNotificationRegisterPush.Data, models.AppBskyNotificationRegisterPush.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Register to receive push notifications, via a specified service, for the requesting account. Requires auth.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyNotificationRegisterPush.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.notification.registerPush', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def unregister_push(
        self,
        data: t.Union[models.AppBskyNotificationUnregisterPush.Data, models.AppBskyNotificationUnregisterPush.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """The inverse of registerPush - inform a specified service that push notifications should no longer be sent to the given token for the requesting account. Requires auth.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyNotificationUnregisterPush.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.notification.unregisterPush', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def update_seen(
        self,
        data: t.Union[models.AppBskyNotificationUpdateSeen.Data, models.AppBskyNotificationUpdateSeen.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Notify server that the requesting account has seen notifications. Requires auth.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyNotificationUpdateSeen.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.notification.updateSeen', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class AppBskyUnspeccedNamespace(AsyncNamespaceBase):
    async def get_age_assurance_state(self, **kwargs: t.Any) -> 'models.AppBskyUnspeccedDefs.AgeAssuranceState':
        """Returns the current state of the age assurance process for an account. This is used to check if the user has completed age assurance or if further action is required.

        Args:
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedDefs.AgeAssuranceState`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getAgeAssuranceState', output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyUnspeccedDefs.AgeAssuranceState)

    async def get_atmosphere_activity_recommendations(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetAtmosphereActivityRecommendations.Params,
                models.AppBskyUnspeccedGetAtmosphereActivityRecommendations.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetAtmosphereActivityRecommendations.Response':
        """Get an ordered skeleton of recommended Standard.site articles and Grain galleries. Intended to be called and hydrated by app.bsky.unspecced.getAtmosphereRecommendedActivity.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetAtmosphereActivityRecommendations.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetAtmosphereActivityRecommendations.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getAtmosphereActivityRecommendations',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedGetAtmosphereActivityRecommendations.Response)

    async def get_atmosphere_apps(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetAtmosphereApps.Params, models.AppBskyUnspeccedGetAtmosphereApps.ParamsDict
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetAtmosphereApps.Response':
        """Get curated Atmosphere apps. Authentication is optional; authenticated requests include viewer-specific profile state and known followers.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetAtmosphereApps.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetAtmosphereApps.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getAtmosphereApps', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyUnspeccedGetAtmosphereApps.Response)

    async def get_atmosphere_explore_article_recommendations(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetAtmosphereExploreArticleRecommendations.Params,
                models.AppBskyUnspeccedGetAtmosphereExploreArticleRecommendations.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetAtmosphereExploreArticleRecommendations.Response':
        """Get a skeleton of recommended Atmosphere Explore articles. Intended to be called and hydrated by app.bsky.unspecced.getAtmosphereExploreTab.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetAtmosphereExploreArticleRecommendations.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetAtmosphereExploreArticleRecommendations.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getAtmosphereExploreArticleRecommendations',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedGetAtmosphereExploreArticleRecommendations.Response)

    async def get_atmosphere_explore_gallery_recommendations(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetAtmosphereExploreGalleryRecommendations.Params,
                models.AppBskyUnspeccedGetAtmosphereExploreGalleryRecommendations.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetAtmosphereExploreGalleryRecommendations.Response':
        """Get a skeleton of recommended Atmosphere Explore Grain galleries. Intended to be called and hydrated by app.bsky.unspecced.getAtmosphereExploreTab.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetAtmosphereExploreGalleryRecommendations.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetAtmosphereExploreGalleryRecommendations.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getAtmosphereExploreGalleryRecommendations',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedGetAtmosphereExploreGalleryRecommendations.Response)

    async def get_atmosphere_explore_publication_recommendations(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetAtmosphereExplorePublicationRecommendations.Params,
                models.AppBskyUnspeccedGetAtmosphereExplorePublicationRecommendations.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetAtmosphereExplorePublicationRecommendations.Response':
        """Get an ordered skeleton of recommended Standard.site publications.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetAtmosphereExplorePublicationRecommendations.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(
            params, models.AppBskyUnspeccedGetAtmosphereExplorePublicationRecommendations.Params
        )
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getAtmosphereExplorePublicationRecommendations',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(
            response, models.AppBskyUnspeccedGetAtmosphereExplorePublicationRecommendations.Response
        )

    async def get_atmosphere_explore_tab(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetAtmosphereExploreTab.Params,
                models.AppBskyUnspeccedGetAtmosphereExploreTab.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetAtmosphereExploreTab.Response':
        """Get Atmosphere Explore content. Articles and photo galleries are recommended when their algorithmic recommendations are enabled for the request, and curated otherwise; other sections are curated. Curated content is selected using the x-atproto-bsky-geo-country, x-atproto-bsky-geo-region, and x-atproto-bsky-topics request headers. Authentication is optional; authenticated requests include viewer-specific profile state.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetAtmosphereExploreTab.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetAtmosphereExploreTab.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getAtmosphereExploreTab',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedGetAtmosphereExploreTab.Response)

    async def get_atmosphere_recommendations(
        self,
        params: t.Union[
            models.AppBskyUnspeccedGetAtmosphereRecommendations.Params,
            models.AppBskyUnspeccedGetAtmosphereRecommendations.ParamsDict,
        ],
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetAtmosphereRecommendations.Response':
        """Get dedicated Atmosphere recommendations of a single kind in recommendation order. Authentication is optional. Unavailable items are omitted, so the response may contain fewer than the requested limit. Send feedback for the returned items to feedUri via feedDid.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetAtmosphereRecommendations.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetAtmosphereRecommendations.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getAtmosphereRecommendations',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedGetAtmosphereRecommendations.Response)

    async def get_atmosphere_recommended_activity(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetAtmosphereRecommendedActivity.Params,
                models.AppBskyUnspeccedGetAtmosphereRecommendedActivity.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetAtmosphereRecommendedActivity.Response':
        """Get mixed Atmosphere Activity recommendations in recommendation order. Authentication is optional. Unavailable items are omitted, so the response may contain fewer than the requested limit. Send feedback for the returned items to feedUri via feedDid.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetAtmosphereRecommendedActivity.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetAtmosphereRecommendedActivity.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getAtmosphereRecommendedActivity',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedGetAtmosphereRecommendedActivity.Response)

    async def get_atmosphere_record_view(
        self,
        params: t.Union[
            models.AppBskyUnspeccedGetAtmosphereRecordView.Params,
            models.AppBskyUnspeccedGetAtmosphereRecordView.ParamsDict,
        ],
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetAtmosphereRecordView.Response':
        """Get a hydrated view of one Atmosphere record. Requires authentication. Without `cid` the latest version of the record is returned; with `cid` exactly that version is returned, never another. Dependencies of the record are always latest. Returns an empty object when the record is missing or not visible. When the record is visible but cannot produce a view, only the associations are returned.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetAtmosphereRecordView.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetAtmosphereRecordView.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getAtmosphereRecordView',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedGetAtmosphereRecordView.Response)

    async def get_atmosphere_record_views(
        self,
        data: t.Union[
            models.AppBskyUnspeccedGetAtmosphereRecordViews.Data,
            models.AppBskyUnspeccedGetAtmosphereRecordViews.DataDict,
        ],
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetAtmosphereRecordViews.Response':
        """Get hydrated views and raw associations for multiple Atmosphere records. Requires authentication. Roots may be latest or pinned to exact CIDs; dependencies are always latest.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetAtmosphereRecordViews.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyUnspeccedGetAtmosphereRecordViews.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.unspecced.getAtmosphereRecordViews',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedGetAtmosphereRecordViews.Response)

    async def get_atmosphere_timeline_v2(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetAtmosphereTimelineV2.Params,
                models.AppBskyUnspeccedGetAtmosphereTimelineV2.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetAtmosphereTimelineV2.Response':
        """Get the requesting account's Atmosphere activity timeline, pre-grouped for rendering. Requires auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetAtmosphereTimelineV2.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetAtmosphereTimelineV2.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getAtmosphereTimelineV2',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedGetAtmosphereTimelineV2.Response)

    async def get_config(self, **kwargs: t.Any) -> 'models.AppBskyUnspeccedGetConfig.Response':
        """Get miscellaneous runtime configuration.

        Args:
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetConfig.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getConfig', output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyUnspeccedGetConfig.Response)

    async def get_onboarding_suggested_starter_packs(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetOnboardingSuggestedStarterPacks.Params,
                models.AppBskyUnspeccedGetOnboardingSuggestedStarterPacks.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetOnboardingSuggestedStarterPacks.Response':
        """Get a list of suggested starterpacks for onboarding.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetOnboardingSuggestedStarterPacks.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetOnboardingSuggestedStarterPacks.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getOnboardingSuggestedStarterPacks',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedGetOnboardingSuggestedStarterPacks.Response)

    async def get_onboarding_suggested_starter_packs_skeleton(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetOnboardingSuggestedStarterPacksSkeleton.Params,
                models.AppBskyUnspeccedGetOnboardingSuggestedStarterPacksSkeleton.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetOnboardingSuggestedStarterPacksSkeleton.Response':
        """Get a skeleton of suggested starterpacks for onboarding. Intended to be called and hydrated by app.bsky.unspecced.getOnboardingSuggestedStarterPacks.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetOnboardingSuggestedStarterPacksSkeleton.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetOnboardingSuggestedStarterPacksSkeleton.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getOnboardingSuggestedStarterPacksSkeleton',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedGetOnboardingSuggestedStarterPacksSkeleton.Response)

    async def get_onboarding_suggested_users_skeleton(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetOnboardingSuggestedUsersSkeleton.Params,
                models.AppBskyUnspeccedGetOnboardingSuggestedUsersSkeleton.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetOnboardingSuggestedUsersSkeleton.Response':
        """Get a skeleton of suggested users for onboarding. Intended to be called and hydrated by app.bsky.unspecced.getSuggestedOnboardingUsers.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetOnboardingSuggestedUsersSkeleton.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetOnboardingSuggestedUsersSkeleton.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getOnboardingSuggestedUsersSkeleton',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedGetOnboardingSuggestedUsersSkeleton.Response)

    async def get_popular_feed_generators(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetPopularFeedGenerators.Params,
                models.AppBskyUnspeccedGetPopularFeedGenerators.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetPopularFeedGenerators.Response':
        """An unspecced view of globally popular feed generators.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetPopularFeedGenerators.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetPopularFeedGenerators.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getPopularFeedGenerators',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedGetPopularFeedGenerators.Response)

    async def get_post_thread_other_v2(
        self,
        params: t.Union[
            models.AppBskyUnspeccedGetPostThreadOtherV2.Params, models.AppBskyUnspeccedGetPostThreadOtherV2.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetPostThreadOtherV2.Response':
        """(NOTE: this endpoint is under development and WILL change without notice. Don't use it until it is moved out of `unspecced` or your application WILL break) Get additional posts under a thread e.g. replies hidden by threadgate. Based on an anchor post at any depth of the tree, returns top-level replies below that anchor. It does not include ancestors nor the anchor itself. This should be called after exhausting `app.bsky.unspecced.getPostThreadV2`. Does not require auth, but additional metadata and filtering will be applied for authed requests.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetPostThreadOtherV2.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetPostThreadOtherV2.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getPostThreadOtherV2', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyUnspeccedGetPostThreadOtherV2.Response)

    async def get_post_thread_v2(
        self,
        params: t.Union[
            models.AppBskyUnspeccedGetPostThreadV2.Params, models.AppBskyUnspeccedGetPostThreadV2.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetPostThreadV2.Response':
        """(NOTE: this endpoint is under development and WILL change without notice. Don't use it until it is moved out of `unspecced` or your application WILL break) Get posts in a thread. It is based in an anchor post at any depth of the tree, and returns posts above it (recursively resolving the parent, without further branching to their replies) and below it (recursive replies, with branching to their replies). Does not require auth, but additional metadata and filtering will be applied for authed requests.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetPostThreadV2.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetPostThreadV2.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getPostThreadV2', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyUnspeccedGetPostThreadV2.Response)

    async def get_suggested_feeds(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetSuggestedFeeds.Params, models.AppBskyUnspeccedGetSuggestedFeeds.ParamsDict
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetSuggestedFeeds.Response':
        """Get a list of suggested feeds.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetSuggestedFeeds.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetSuggestedFeeds.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getSuggestedFeeds', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyUnspeccedGetSuggestedFeeds.Response)

    async def get_suggested_feeds_skeleton(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetSuggestedFeedsSkeleton.Params,
                models.AppBskyUnspeccedGetSuggestedFeedsSkeleton.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetSuggestedFeedsSkeleton.Response':
        """Get a skeleton of suggested feeds. Intended to be called and hydrated by app.bsky.unspecced.getSuggestedFeeds.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetSuggestedFeedsSkeleton.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetSuggestedFeedsSkeleton.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getSuggestedFeedsSkeleton',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedGetSuggestedFeedsSkeleton.Response)

    async def get_suggested_onboarding_users(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetSuggestedOnboardingUsers.Params,
                models.AppBskyUnspeccedGetSuggestedOnboardingUsers.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetSuggestedOnboardingUsers.Response':
        """Get a list of suggested users for onboarding.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetSuggestedOnboardingUsers.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetSuggestedOnboardingUsers.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getSuggestedOnboardingUsers',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedGetSuggestedOnboardingUsers.Response)

    async def get_suggested_starter_packs(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetSuggestedStarterPacks.Params,
                models.AppBskyUnspeccedGetSuggestedStarterPacks.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetSuggestedStarterPacks.Response':
        """Get a list of suggested starterpacks.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetSuggestedStarterPacks.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetSuggestedStarterPacks.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getSuggestedStarterPacks',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedGetSuggestedStarterPacks.Response)

    async def get_suggested_starter_packs_skeleton(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetSuggestedStarterPacksSkeleton.Params,
                models.AppBskyUnspeccedGetSuggestedStarterPacksSkeleton.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetSuggestedStarterPacksSkeleton.Response':
        """Get a skeleton of suggested starterpacks. Intended to be called and hydrated by app.bsky.unspecced.getSuggestedStarterpacks.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetSuggestedStarterPacksSkeleton.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetSuggestedStarterPacksSkeleton.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getSuggestedStarterPacksSkeleton',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedGetSuggestedStarterPacksSkeleton.Response)

    async def get_suggested_users(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetSuggestedUsers.Params, models.AppBskyUnspeccedGetSuggestedUsers.ParamsDict
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetSuggestedUsers.Response':
        """Get a list of suggested users.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetSuggestedUsers.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetSuggestedUsers.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getSuggestedUsers', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyUnspeccedGetSuggestedUsers.Response)

    async def get_suggested_users_for_discover(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetSuggestedUsersForDiscover.Params,
                models.AppBskyUnspeccedGetSuggestedUsersForDiscover.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetSuggestedUsersForDiscover.Response':
        """Get a list of suggested users for the Discover page.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetSuggestedUsersForDiscover.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetSuggestedUsersForDiscover.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getSuggestedUsersForDiscover',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedGetSuggestedUsersForDiscover.Response)

    async def get_suggested_users_for_discover_skeleton(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetSuggestedUsersForDiscoverSkeleton.Params,
                models.AppBskyUnspeccedGetSuggestedUsersForDiscoverSkeleton.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetSuggestedUsersForDiscoverSkeleton.Response':
        """Get a skeleton of suggested users for the Discover page. Intended to be called and hydrated by app.bsky.unspecced.getSuggestedUsersForDiscover.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetSuggestedUsersForDiscoverSkeleton.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetSuggestedUsersForDiscoverSkeleton.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getSuggestedUsersForDiscoverSkeleton',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedGetSuggestedUsersForDiscoverSkeleton.Response)

    async def get_suggested_users_for_explore(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetSuggestedUsersForExplore.Params,
                models.AppBskyUnspeccedGetSuggestedUsersForExplore.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetSuggestedUsersForExplore.Response':
        """Get a list of suggested users for the Explore page.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetSuggestedUsersForExplore.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetSuggestedUsersForExplore.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getSuggestedUsersForExplore',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedGetSuggestedUsersForExplore.Response)

    async def get_suggested_users_for_explore_skeleton(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetSuggestedUsersForExploreSkeleton.Params,
                models.AppBskyUnspeccedGetSuggestedUsersForExploreSkeleton.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetSuggestedUsersForExploreSkeleton.Response':
        """Get a skeleton of suggested users for the Explore page. Intended to be called and hydrated by app.bsky.unspecced.getSuggestedUsersForExplore.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetSuggestedUsersForExploreSkeleton.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetSuggestedUsersForExploreSkeleton.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getSuggestedUsersForExploreSkeleton',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedGetSuggestedUsersForExploreSkeleton.Response)

    async def get_suggested_users_for_see_more(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetSuggestedUsersForSeeMore.Params,
                models.AppBskyUnspeccedGetSuggestedUsersForSeeMore.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetSuggestedUsersForSeeMore.Response':
        """Get a list of suggested users for the See More page.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetSuggestedUsersForSeeMore.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetSuggestedUsersForSeeMore.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getSuggestedUsersForSeeMore',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedGetSuggestedUsersForSeeMore.Response)

    async def get_suggested_users_for_see_more_skeleton(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetSuggestedUsersForSeeMoreSkeleton.Params,
                models.AppBskyUnspeccedGetSuggestedUsersForSeeMoreSkeleton.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetSuggestedUsersForSeeMoreSkeleton.Response':
        """Get a skeleton of suggested users for the See More page. Intended to be called and hydrated by app.bsky.unspecced.getSuggestedUsersForSeeMore.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetSuggestedUsersForSeeMoreSkeleton.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetSuggestedUsersForSeeMoreSkeleton.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getSuggestedUsersForSeeMoreSkeleton',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedGetSuggestedUsersForSeeMoreSkeleton.Response)

    async def get_suggested_users_skeleton(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetSuggestedUsersSkeleton.Params,
                models.AppBskyUnspeccedGetSuggestedUsersSkeleton.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetSuggestedUsersSkeleton.Response':
        """Get a skeleton of suggested users. Intended to be called and hydrated by app.bsky.unspecced.getSuggestedUsers.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetSuggestedUsersSkeleton.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetSuggestedUsersSkeleton.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getSuggestedUsersSkeleton',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedGetSuggestedUsersSkeleton.Response)

    async def get_suggestions_skeleton(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetSuggestionsSkeleton.Params,
                models.AppBskyUnspeccedGetSuggestionsSkeleton.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetSuggestionsSkeleton.Response':
        """Get a skeleton of suggested actors. Intended to be called and then hydrated through app.bsky.actor.getSuggestions.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetSuggestionsSkeleton.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetSuggestionsSkeleton.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getSuggestionsSkeleton',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedGetSuggestionsSkeleton.Response)

    async def get_tagged_suggestions(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetTaggedSuggestions.Params,
                models.AppBskyUnspeccedGetTaggedSuggestions.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetTaggedSuggestions.Response':
        """Get a list of suggestions (feeds and users) tagged with categories.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetTaggedSuggestions.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetTaggedSuggestions.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getTaggedSuggestions', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyUnspeccedGetTaggedSuggestions.Response)

    async def get_trending_topics(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetTrendingTopics.Params, models.AppBskyUnspeccedGetTrendingTopics.ParamsDict
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetTrendingTopics.Response':
        """Get a list of trending topics.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetTrendingTopics.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetTrendingTopics.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getTrendingTopics', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyUnspeccedGetTrendingTopics.Response)

    async def get_trends(
        self,
        params: t.Optional[
            t.Union[models.AppBskyUnspeccedGetTrends.Params, models.AppBskyUnspeccedGetTrends.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetTrends.Response':
        """Get the current trends on the network.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetTrends.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetTrends.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getTrends', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyUnspeccedGetTrends.Response)

    async def get_trends_skeleton(
        self,
        params: t.Optional[
            t.Union[
                models.AppBskyUnspeccedGetTrendsSkeleton.Params, models.AppBskyUnspeccedGetTrendsSkeleton.ParamsDict
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedGetTrendsSkeleton.Response':
        """Get the skeleton of trends on the network. Intended to be called and then hydrated through app.bsky.unspecced.getTrends.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedGetTrendsSkeleton.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedGetTrendsSkeleton.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.getTrendsSkeleton', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyUnspeccedGetTrendsSkeleton.Response)

    async def init_age_assurance(
        self,
        data: t.Union[models.AppBskyUnspeccedInitAgeAssurance.Data, models.AppBskyUnspeccedInitAgeAssurance.DataDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedDefs.AgeAssuranceState':
        """Initiate age assurance for an account. This is a one-time action that will start the process of verifying the user's age.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedDefs.AgeAssuranceState`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyUnspeccedInitAgeAssurance.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.unspecced.initAgeAssurance',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedDefs.AgeAssuranceState)

    async def search_actors_skeleton(
        self,
        params: t.Union[
            models.AppBskyUnspeccedSearchActorsSkeleton.Params, models.AppBskyUnspeccedSearchActorsSkeleton.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedSearchActorsSkeleton.Response':
        """Backend Actors (profile) search, returns only skeleton.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedSearchActorsSkeleton.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedSearchActorsSkeleton.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.searchActorsSkeleton', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyUnspeccedSearchActorsSkeleton.Response)

    async def search_posts_skeleton(
        self,
        params: t.Union[
            models.AppBskyUnspeccedSearchPostsSkeleton.Params, models.AppBskyUnspeccedSearchPostsSkeleton.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedSearchPostsSkeleton.Response':
        """Backend Posts search, returns only skeleton.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedSearchPostsSkeleton.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedSearchPostsSkeleton.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.searchPostsSkeleton', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyUnspeccedSearchPostsSkeleton.Response)

    async def search_starter_packs_skeleton(
        self,
        params: t.Union[
            models.AppBskyUnspeccedSearchStarterPacksSkeleton.Params,
            models.AppBskyUnspeccedSearchStarterPacksSkeleton.ParamsDict,
        ],
        **kwargs: t.Any,
    ) -> 'models.AppBskyUnspeccedSearchStarterPacksSkeleton.Response':
        """Backend Starter Pack search, returns only skeleton.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyUnspeccedSearchStarterPacksSkeleton.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyUnspeccedSearchStarterPacksSkeleton.Params)
        response = await self._client.invoke_query(
            'app.bsky.unspecced.searchStarterPacksSkeleton',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyUnspeccedSearchStarterPacksSkeleton.Response)


class AppBskyVideoNamespace(AsyncNamespaceBase):
    async def abort_upload(
        self,
        data: t.Union[models.AppBskyVideoAbortUpload.Data, models.AppBskyVideoAbortUpload.DataDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyVideoAbortUpload.Response':
        """Abort an upload only while it is created, releasing its quota reservation immediately. Terminal sessions are unchanged and return their terminal outcome. A finishing session returns UploadNotReady.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyVideoAbortUpload.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyVideoAbortUpload.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.video.abortUpload',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyVideoAbortUpload.Response)

    async def finish_upload(
        self,
        data: t.Union[models.AppBskyVideoFinishUpload.Data, models.AppBskyVideoFinishUpload.DataDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyVideoFinishUpload.Response':
        """Finish an upload. This call is idempotent and safe to retry. On deduplication completedJobId may differ from the input jobId; poll getJobStatus with completedJobId. Probe-based validation failures surface later as JOB_STATE_FAILED from getJobStatus, not as errors from this call.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyVideoFinishUpload.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyVideoFinishUpload.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.video.finishUpload',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyVideoFinishUpload.Response)

    async def get_job_status(
        self,
        params: t.Union[models.AppBskyVideoGetJobStatus.Params, models.AppBskyVideoGetJobStatus.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyVideoGetJobStatus.Response':
        """Get status details for a video processing job.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyVideoGetJobStatus.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyVideoGetJobStatus.Params)
        response = await self._client.invoke_query(
            'app.bsky.video.getJobStatus', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyVideoGetJobStatus.Response)

    async def get_upload_limits(self, **kwargs: t.Any) -> 'models.AppBskyVideoGetUploadLimits.Response':
        """Get video upload limits for the authenticated user.

        Args:
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyVideoGetUploadLimits.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_query(
            'app.bsky.video.getUploadLimits', output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyVideoGetUploadLimits.Response)

    async def get_upload_status(
        self,
        params: t.Union[models.AppBskyVideoGetUploadStatus.Params, models.AppBskyVideoGetUploadStatus.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyVideoGetUploadStatus.Response':
        """Get the authoritative status of the upload phase. Terminal states remain readable. completedJobId and jobStatus are present only for completed sessions; failureReason is present only for failed sessions.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyVideoGetUploadStatus.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyVideoGetUploadStatus.Params)
        response = await self._client.invoke_query(
            'app.bsky.video.getUploadStatus', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.AppBskyVideoGetUploadStatus.Response)

    async def start_upload(
        self,
        data: t.Union[models.AppBskyVideoStartUpload.Data, models.AppBskyVideoStartUpload.DataDict],
        **kwargs: t.Any,
    ) -> 'models.AppBskyVideoStartUpload.Response':
        """Start a multipart video upload. The declared size is exact, while optional media properties are advisory and used only for early failure; the authoritative probe runs asynchronously after upload.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyVideoStartUpload.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.AppBskyVideoStartUpload.Data)
        response = await self._client.invoke_procedure(
            'app.bsky.video.startUpload',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyVideoStartUpload.Response)

    async def upload_part(
        self,
        params: t.Union[models.AppBskyVideoUploadPart.Params, models.AppBskyVideoUploadPart.ParamsDict],
        data: 'models.AppBskyVideoUploadPart.Data',
        **kwargs: t.Any,
    ) -> 'models.AppBskyVideoUploadPart.Response':
        """Upload one part. Parts are idempotent and may be retried or re-sent while the session is created. Each expected length is derived from the upload size and part size, and Content-Length must match exactly. ETags are never exposed to clients.

        Args:
            params: Parameters.
            data: Input data alias.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyVideoUploadPart.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.AppBskyVideoUploadPart.Params)
        response = await self._client.invoke_procedure(
            'app.bsky.video.uploadPart',
            params=params_model,
            data=data,
            input_encoding='application/octet-stream',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyVideoUploadPart.Response)

    async def upload_video(
        self, data: 'models.AppBskyVideoUploadVideo.Data', **kwargs: t.Any
    ) -> 'models.AppBskyVideoUploadVideo.Response':
        """Upload a video to be processed then stored on the PDS.

        Args:
            data: Input data alias.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.AppBskyVideoUploadVideo.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_procedure(
            'app.bsky.video.uploadVideo',
            data=data,
            input_encoding='video/mp4',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.AppBskyVideoUploadVideo.Response)


class ChatNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.bsky = ChatBskyNamespace(self._client)


class ChatBskyNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.actor = ChatBskyActorNamespace(self._client)
        self.convo = ChatBskyConvoNamespace(self._client)
        self.group = ChatBskyGroupNamespace(self._client)
        self.moderation = ChatBskyModerationNamespace(self._client)
        self.notification = ChatBskyNotificationNamespace(self._client)


class ChatBskyActorDeclarationRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.ChatBskyActorDeclaration.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyActorDeclaration.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='chat.bsky.actor.declaration', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.ChatBskyActorDeclaration.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.ChatBskyActorDeclaration.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.ChatBskyActorDeclaration.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyActorDeclaration.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='chat.bsky.actor.declaration',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.ChatBskyActorDeclaration.ListRecordsResponse(
            records={
                record.uri: t.cast('models.ChatBskyActorDeclaration.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.ChatBskyActorDeclaration.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.ChatBskyActorDeclaration.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyActorDeclaration.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='chat.bsky.actor.declaration',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.ChatBskyActorDeclaration.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='chat.bsky.actor.declaration',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class ChatBskyActorNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.declaration = ChatBskyActorDeclarationRecord(self._client)

    async def delete_account(self, **kwargs: t.Any) -> 'models.ChatBskyActorDeleteAccount.Response':
        """Delete account.

        Args:
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyActorDeleteAccount.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_procedure(
            'chat.bsky.actor.deleteAccount', output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ChatBskyActorDeleteAccount.Response)

    async def export_account_data(self, **kwargs: t.Any) -> 'models.ChatBskyActorExportAccountData.Response':
        """Export account data.

        Args:
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyActorExportAccountData.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_query(
            'chat.bsky.actor.exportAccountData', output_encoding='application/jsonl', **kwargs
        )
        return get_response_model(response, models.ChatBskyActorExportAccountData.Response)

    async def get_status(self, **kwargs: t.Any) -> 'models.ChatBskyActorGetStatus.Response':
        """Get the authenticated viewer's chat status: whether their account is chat-disabled and whether their group-membership additions are restricted to accounts they follow.

        Args:
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyActorGetStatus.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_query(
            'chat.bsky.actor.getStatus', output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ChatBskyActorGetStatus.Response)


class ChatBskyConvoNamespace(AsyncNamespaceBase):
    async def accept_convo(
        self,
        data: t.Union[models.ChatBskyConvoAcceptConvo.Data, models.ChatBskyConvoAcceptConvo.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyConvoAcceptConvo.Response':
        """Marks a conversation as accepted, so it is shown in the list of accepted convos instead on the request convos.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyConvoAcceptConvo.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyConvoAcceptConvo.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.convo.acceptConvo',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyConvoAcceptConvo.Response)

    async def add_reaction(
        self,
        data: t.Union[models.ChatBskyConvoAddReaction.Data, models.ChatBskyConvoAddReaction.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyConvoAddReaction.Response':
        """Adds an emoji reaction to a message. Requires authentication. It is idempotent, so multiple calls from the same user with the same emoji result in a single reaction.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyConvoAddReaction.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyConvoAddReaction.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.convo.addReaction',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyConvoAddReaction.Response)

    async def delete_message_for_self(
        self,
        data: t.Union[models.ChatBskyConvoDeleteMessageForSelf.Data, models.ChatBskyConvoDeleteMessageForSelf.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyConvoDefs.DeletedMessageView':
        """Marks a message as deleted for the viewer, so they won't see that message in future enumerations.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyConvoDefs.DeletedMessageView`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyConvoDeleteMessageForSelf.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.convo.deleteMessageForSelf',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyConvoDefs.DeletedMessageView)

    async def get_convo(
        self,
        params: t.Union[models.ChatBskyConvoGetConvo.Params, models.ChatBskyConvoGetConvo.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyConvoGetConvo.Response':
        """Gets an existing conversation by its ID.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyConvoGetConvo.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ChatBskyConvoGetConvo.Params)
        response = await self._client.invoke_query(
            'chat.bsky.convo.getConvo', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ChatBskyConvoGetConvo.Response)

    async def get_convo_availability(
        self,
        params: t.Union[
            models.ChatBskyConvoGetConvoAvailability.Params, models.ChatBskyConvoGetConvoAvailability.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyConvoGetConvoAvailability.Response':
        """Check whether the requester and the other members can start a 1-1 chat. Only applicable to direct (non-group) conversations. If an existing convo is found for these members, it is returned. Does not create a new convo if it doesn't exist.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyConvoGetConvoAvailability.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ChatBskyConvoGetConvoAvailability.Params)
        response = await self._client.invoke_query(
            'chat.bsky.convo.getConvoAvailability', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ChatBskyConvoGetConvoAvailability.Response)

    async def get_convo_for_members(
        self,
        params: t.Union[
            models.ChatBskyConvoGetConvoForMembers.Params, models.ChatBskyConvoGetConvoForMembers.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyConvoGetConvoForMembers.Response':
        """Get or create a 1-1 conversation for the given members. Always returns the same direct (non-group) conversation. To create a group conversation, use createGroup.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyConvoGetConvoForMembers.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ChatBskyConvoGetConvoForMembers.Params)
        response = await self._client.invoke_query(
            'chat.bsky.convo.getConvoForMembers', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ChatBskyConvoGetConvoForMembers.Response)

    async def get_convo_members(
        self,
        params: t.Union[models.ChatBskyConvoGetConvoMembers.Params, models.ChatBskyConvoGetConvoMembers.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyConvoGetConvoMembers.Response':
        """Returns a paginated list of members from a conversation.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyConvoGetConvoMembers.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ChatBskyConvoGetConvoMembers.Params)
        response = await self._client.invoke_query(
            'chat.bsky.convo.getConvoMembers', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ChatBskyConvoGetConvoMembers.Response)

    async def get_log(
        self,
        params: t.Optional[t.Union[models.ChatBskyConvoGetLog.Params, models.ChatBskyConvoGetLog.ParamsDict]] = None,
        **kwargs: t.Any,
    ) -> 'models.ChatBskyConvoGetLog.Response':
        """Get log.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyConvoGetLog.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ChatBskyConvoGetLog.Params)
        response = await self._client.invoke_query(
            'chat.bsky.convo.getLog', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ChatBskyConvoGetLog.Response)

    async def get_messages(
        self,
        params: t.Union[models.ChatBskyConvoGetMessages.Params, models.ChatBskyConvoGetMessages.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyConvoGetMessages.Response':
        """Returns a page of messages from a conversation.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyConvoGetMessages.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ChatBskyConvoGetMessages.Params)
        response = await self._client.invoke_query(
            'chat.bsky.convo.getMessages', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ChatBskyConvoGetMessages.Response)

    async def get_unread_counts(
        self,
        params: t.Optional[
            t.Union[models.ChatBskyConvoGetUnreadCounts.Params, models.ChatBskyConvoGetUnreadCounts.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ChatBskyConvoGetUnreadCounts.Response':
        """Returns unread conversation counts for conversations that are unlocked, not muted, split by convo status. Direct convos are excluded when a block relationship exists between the actor and the other member, or when the other member's account is deleted or deactivated. Group convos are considered unread if they have unread join request counts.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyConvoGetUnreadCounts.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ChatBskyConvoGetUnreadCounts.Params)
        response = await self._client.invoke_query(
            'chat.bsky.convo.getUnreadCounts', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ChatBskyConvoGetUnreadCounts.Response)

    async def leave_convo(
        self,
        data: t.Union[models.ChatBskyConvoLeaveConvo.Data, models.ChatBskyConvoLeaveConvo.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyConvoLeaveConvo.Response':
        """Leaves a conversation (direct or group). For group, this effectively removes membership. For direct, membership is never removed, only changed to remove from enumerations by the user who left.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyConvoLeaveConvo.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyConvoLeaveConvo.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.convo.leaveConvo',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyConvoLeaveConvo.Response)

    async def list_convo_requests(
        self,
        params: t.Optional[
            t.Union[models.ChatBskyConvoListConvoRequests.Params, models.ChatBskyConvoListConvoRequests.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ChatBskyConvoListConvoRequests.Response':
        """Returns a page of incoming conversation requests for the user. Direct convo requests are returned as convoView; group join requests made by the user are returned as joinRequestConvoView.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyConvoListConvoRequests.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ChatBskyConvoListConvoRequests.Params)
        response = await self._client.invoke_query(
            'chat.bsky.convo.listConvoRequests', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ChatBskyConvoListConvoRequests.Response)

    async def list_convos(
        self,
        params: t.Optional[
            t.Union[models.ChatBskyConvoListConvos.Params, models.ChatBskyConvoListConvos.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ChatBskyConvoListConvos.Response':
        """Returns a page of conversations (direct or group) for the user.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyConvoListConvos.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ChatBskyConvoListConvos.Params)
        response = await self._client.invoke_query(
            'chat.bsky.convo.listConvos', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ChatBskyConvoListConvos.Response)

    async def lock_convo(
        self, data: t.Union[models.ChatBskyConvoLockConvo.Data, models.ChatBskyConvoLockConvo.DataDict], **kwargs: t.Any
    ) -> 'models.ChatBskyConvoLockConvo.Response':
        """Locks a group convo so no more content (messages, reactions) can be added to it.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyConvoLockConvo.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyConvoLockConvo.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.convo.lockConvo',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyConvoLockConvo.Response)

    async def mute_convo(
        self, data: t.Union[models.ChatBskyConvoMuteConvo.Data, models.ChatBskyConvoMuteConvo.DataDict], **kwargs: t.Any
    ) -> 'models.ChatBskyConvoMuteConvo.Response':
        """Mutes a conversation, preventing notifications related to it.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyConvoMuteConvo.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyConvoMuteConvo.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.convo.muteConvo',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyConvoMuteConvo.Response)

    async def remove_reaction(
        self,
        data: t.Union[models.ChatBskyConvoRemoveReaction.Data, models.ChatBskyConvoRemoveReaction.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyConvoRemoveReaction.Response':
        """Removes an emoji reaction from a message. Requires authentication. It is idempotent, so multiple calls from the same user with the same emoji result in that reaction not being present, even if it already wasn't.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyConvoRemoveReaction.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyConvoRemoveReaction.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.convo.removeReaction',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyConvoRemoveReaction.Response)

    async def send_message(
        self,
        data: t.Union[models.ChatBskyConvoSendMessage.Data, models.ChatBskyConvoSendMessage.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyConvoDefs.MessageView':
        """Sends a message to a conversation.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyConvoDefs.MessageView`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyConvoSendMessage.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.convo.sendMessage',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyConvoDefs.MessageView)

    async def send_message_batch(
        self,
        data: t.Union[models.ChatBskyConvoSendMessageBatch.Data, models.ChatBskyConvoSendMessageBatch.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyConvoSendMessageBatch.Response':
        """Sends a batch of messages to a conversation.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyConvoSendMessageBatch.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyConvoSendMessageBatch.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.convo.sendMessageBatch',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyConvoSendMessageBatch.Response)

    async def unlock_convo(
        self,
        data: t.Union[models.ChatBskyConvoUnlockConvo.Data, models.ChatBskyConvoUnlockConvo.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyConvoUnlockConvo.Response':
        """Unlocks a group convo so it is able to receive new content.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyConvoUnlockConvo.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyConvoUnlockConvo.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.convo.unlockConvo',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyConvoUnlockConvo.Response)

    async def unmute_convo(
        self,
        data: t.Union[models.ChatBskyConvoUnmuteConvo.Data, models.ChatBskyConvoUnmuteConvo.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyConvoUnmuteConvo.Response':
        """Unmutes a conversation, allowing notifications related to it.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyConvoUnmuteConvo.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyConvoUnmuteConvo.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.convo.unmuteConvo',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyConvoUnmuteConvo.Response)

    async def update_all_read(
        self,
        data: t.Optional[
            t.Union[models.ChatBskyConvoUpdateAllRead.Data, models.ChatBskyConvoUpdateAllRead.DataDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ChatBskyConvoUpdateAllRead.Response':
        """Sets conversations from a user as read to the latest message, with filters.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyConvoUpdateAllRead.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyConvoUpdateAllRead.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.convo.updateAllRead',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyConvoUpdateAllRead.Response)

    async def update_read(
        self,
        data: t.Union[models.ChatBskyConvoUpdateRead.Data, models.ChatBskyConvoUpdateRead.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyConvoUpdateRead.Response':
        """Updates the read state of a conversation from, optionally specifying the last read message.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyConvoUpdateRead.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyConvoUpdateRead.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.convo.updateRead',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyConvoUpdateRead.Response)


class ChatBskyGroupNamespace(AsyncNamespaceBase):
    async def add_members(
        self,
        data: t.Union[models.ChatBskyGroupAddMembers.Data, models.ChatBskyGroupAddMembers.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyGroupAddMembers.Response':
        """Adds members to a group. The members are added in 'request' status, so they have to accept it. This creates convo memberships.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyGroupAddMembers.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyGroupAddMembers.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.group.addMembers',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyGroupAddMembers.Response)

    async def approve_join_request(
        self,
        data: t.Union[models.ChatBskyGroupApproveJoinRequest.Data, models.ChatBskyGroupApproveJoinRequest.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyGroupApproveJoinRequest.Response':
        """Approves a request to join a group (via join link) the user owns. Action taken by the group owner.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyGroupApproveJoinRequest.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyGroupApproveJoinRequest.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.group.approveJoinRequest',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyGroupApproveJoinRequest.Response)

    async def create_group(
        self,
        data: t.Union[models.ChatBskyGroupCreateGroup.Data, models.ChatBskyGroupCreateGroup.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyGroupCreateGroup.Response':
        """Creates a group convo, specifying the members to be added to it. Unlike getConvoForMembers, this isn't idempotent. It will create new groups even if the membership is identical to pre-existing groups. Will create 'request' membership for all members, except the owner who is 'accepted'.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyGroupCreateGroup.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyGroupCreateGroup.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.group.createGroup',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyGroupCreateGroup.Response)

    async def create_join_link(
        self,
        data: t.Union[models.ChatBskyGroupCreateJoinLink.Data, models.ChatBskyGroupCreateJoinLink.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyGroupCreateJoinLink.Response':
        """Creates a join link for the group convo.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyGroupCreateJoinLink.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyGroupCreateJoinLink.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.group.createJoinLink',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyGroupCreateJoinLink.Response)

    async def disable_join_link(
        self,
        data: t.Union[models.ChatBskyGroupDisableJoinLink.Data, models.ChatBskyGroupDisableJoinLink.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyGroupDisableJoinLink.Response':
        """Disables the active join link for the group convo.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyGroupDisableJoinLink.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyGroupDisableJoinLink.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.group.disableJoinLink',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyGroupDisableJoinLink.Response)

    async def edit_group(
        self, data: t.Union[models.ChatBskyGroupEditGroup.Data, models.ChatBskyGroupEditGroup.DataDict], **kwargs: t.Any
    ) -> 'models.ChatBskyGroupEditGroup.Response':
        """Edits group settings.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyGroupEditGroup.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyGroupEditGroup.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.group.editGroup',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyGroupEditGroup.Response)

    async def edit_join_link(
        self,
        data: t.Union[models.ChatBskyGroupEditJoinLink.Data, models.ChatBskyGroupEditJoinLink.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyGroupEditJoinLink.Response':
        """Edits the existing join link settings for the group convo.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyGroupEditJoinLink.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyGroupEditJoinLink.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.group.editJoinLink',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyGroupEditJoinLink.Response)

    async def enable_join_link(
        self,
        data: t.Union[models.ChatBskyGroupEnableJoinLink.Data, models.ChatBskyGroupEnableJoinLink.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyGroupEnableJoinLink.Response':
        """Re-enables a previously disabled join link for the group convo.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyGroupEnableJoinLink.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyGroupEnableJoinLink.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.group.enableJoinLink',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyGroupEnableJoinLink.Response)

    async def get_join_link_previews(
        self,
        params: t.Union[
            models.ChatBskyGroupGetJoinLinkPreviews.Params, models.ChatBskyGroupGetJoinLinkPreviews.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyGroupGetJoinLinkPreviews.Response':
        """Get public information about groups from join links. The output array matches the input codes one-to-one by position (and each view also carries its 'code'). Disabled codes return a disabledJoinLinkPreviewView, and codes that do not map to a previewable link return an invalidJoinLinkPreviewView.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyGroupGetJoinLinkPreviews.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ChatBskyGroupGetJoinLinkPreviews.Params)
        response = await self._client.invoke_query(
            'chat.bsky.group.getJoinLinkPreviews', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ChatBskyGroupGetJoinLinkPreviews.Response)

    async def list_join_requests(
        self,
        params: t.Union[models.ChatBskyGroupListJoinRequests.Params, models.ChatBskyGroupListJoinRequests.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyGroupListJoinRequests.Response':
        """Lists a page of request to join a group (via join link) the user owns. Shows the data from the owner's point of view.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyGroupListJoinRequests.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ChatBskyGroupListJoinRequests.Params)
        response = await self._client.invoke_query(
            'chat.bsky.group.listJoinRequests', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ChatBskyGroupListJoinRequests.Response)

    async def list_mutual_groups(
        self,
        params: t.Union[models.ChatBskyGroupListMutualGroups.Params, models.ChatBskyGroupListMutualGroups.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyGroupListMutualGroups.Response':
        """Returns a page of group conversations that both the requester and the specified actor are members of.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyGroupListMutualGroups.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ChatBskyGroupListMutualGroups.Params)
        response = await self._client.invoke_query(
            'chat.bsky.group.listMutualGroups', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ChatBskyGroupListMutualGroups.Response)

    async def reject_join_request(
        self,
        data: t.Union[models.ChatBskyGroupRejectJoinRequest.Data, models.ChatBskyGroupRejectJoinRequest.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyGroupRejectJoinRequest.Response':
        """Rejects a request to join a group (via join link) the user owns. Action taken by the group owner.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyGroupRejectJoinRequest.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyGroupRejectJoinRequest.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.group.rejectJoinRequest',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyGroupRejectJoinRequest.Response)

    async def remove_members(
        self,
        data: t.Union[models.ChatBskyGroupRemoveMembers.Data, models.ChatBskyGroupRemoveMembers.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyGroupRemoveMembers.Response':
        """Removes members from a group. This deletes convo memberships, doesn't just set a status.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyGroupRemoveMembers.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyGroupRemoveMembers.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.group.removeMembers',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyGroupRemoveMembers.Response)

    async def request_join(
        self,
        data: t.Union[models.ChatBskyGroupRequestJoin.Data, models.ChatBskyGroupRequestJoin.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyGroupRequestJoin.Response':
        """Sends a request to join a group (via join link) to the group owner. Action taken by the prospective group member.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyGroupRequestJoin.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyGroupRequestJoin.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.group.requestJoin',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyGroupRequestJoin.Response)

    async def update_join_requests_read(
        self,
        data: t.Union[
            models.ChatBskyGroupUpdateJoinRequestsRead.Data, models.ChatBskyGroupUpdateJoinRequestsRead.DataDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyGroupUpdateJoinRequestsRead.Response':
        """Marks all join requests as read for the group owner.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyGroupUpdateJoinRequestsRead.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyGroupUpdateJoinRequestsRead.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.group.updateJoinRequestsRead',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyGroupUpdateJoinRequestsRead.Response)

    async def withdraw_join_request(
        self,
        data: t.Union[models.ChatBskyGroupWithdrawJoinRequest.Data, models.ChatBskyGroupWithdrawJoinRequest.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyGroupWithdrawJoinRequest.Response':
        """Withdraws a pending request to join a group. Action taken by the prospective member who originally requested to join.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyGroupWithdrawJoinRequest.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyGroupWithdrawJoinRequest.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.group.withdrawJoinRequest',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyGroupWithdrawJoinRequest.Response)


class ChatBskyModerationNamespace(AsyncNamespaceBase):
    async def get_actor_metadata(
        self,
        params: t.Union[
            models.ChatBskyModerationGetActorMetadata.Params, models.ChatBskyModerationGetActorMetadata.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyModerationGetActorMetadata.Response':
        """Get actor metadata.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyModerationGetActorMetadata.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ChatBskyModerationGetActorMetadata.Params)
        response = await self._client.invoke_query(
            'chat.bsky.moderation.getActorMetadata', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ChatBskyModerationGetActorMetadata.Response)

    async def get_convo(
        self,
        params: t.Union[models.ChatBskyModerationGetConvo.Params, models.ChatBskyModerationGetConvo.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyModerationGetConvo.Response':
        """Gets an existing conversation by its ID, for moderation purposes. Does not require the requester to be a member of the conversation.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyModerationGetConvo.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ChatBskyModerationGetConvo.Params)
        response = await self._client.invoke_query(
            'chat.bsky.moderation.getConvo', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ChatBskyModerationGetConvo.Response)

    async def get_convo_members(
        self,
        params: t.Union[
            models.ChatBskyModerationGetConvoMembers.Params, models.ChatBskyModerationGetConvoMembers.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyModerationGetConvoMembers.Response':
        """Returns a paginated list of members from a conversation, for moderation purposes. Does not require the requester to be a member of the conversation.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyModerationGetConvoMembers.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ChatBskyModerationGetConvoMembers.Params)
        response = await self._client.invoke_query(
            'chat.bsky.moderation.getConvoMembers', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ChatBskyModerationGetConvoMembers.Response)

    async def get_convos(
        self,
        params: t.Union[models.ChatBskyModerationGetConvos.Params, models.ChatBskyModerationGetConvos.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyModerationGetConvos.Response':
        """Gets existing conversations by their IDs, for moderation purposes. Does not require the requester to be a member of the conversations. Unknown IDs are silently omitted from the response.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyModerationGetConvos.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ChatBskyModerationGetConvos.Params)
        response = await self._client.invoke_query(
            'chat.bsky.moderation.getConvos', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ChatBskyModerationGetConvos.Response)

    async def get_message_context(
        self,
        params: t.Union[
            models.ChatBskyModerationGetMessageContext.Params, models.ChatBskyModerationGetMessageContext.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ChatBskyModerationGetMessageContext.Response':
        """Get message context.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyModerationGetMessageContext.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ChatBskyModerationGetMessageContext.Params)
        response = await self._client.invoke_query(
            'chat.bsky.moderation.getMessageContext', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ChatBskyModerationGetMessageContext.Response)

    async def update_actor_access(
        self,
        data: t.Union[
            models.ChatBskyModerationUpdateActorAccess.Data, models.ChatBskyModerationUpdateActorAccess.DataDict
        ],
        **kwargs: t.Any,
    ) -> bool:
        """Update actor access.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyModerationUpdateActorAccess.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.moderation.updateActorAccess', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class ChatBskyNotificationNamespace(AsyncNamespaceBase):
    async def get_preferences(self, **kwargs: t.Any) -> 'models.ChatBskyNotificationGetPreferences.Response':
        """Get the requesting account's chat notification preferences. Defaults are returned for accounts that have not set any preferences. Requires auth.

        Args:
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyNotificationGetPreferences.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_query(
            'chat.bsky.notification.getPreferences', output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ChatBskyNotificationGetPreferences.Response)

    async def put_preferences(
        self,
        data: t.Optional[
            t.Union[models.ChatBskyNotificationPutPreferences.Data, models.ChatBskyNotificationPutPreferences.DataDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ChatBskyNotificationPutPreferences.Response':
        """Set the requesting account's chat notification preferences. Only the provided preferences are updated; omitted preferences are left unchanged.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ChatBskyNotificationPutPreferences.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ChatBskyNotificationPutPreferences.Data)
        response = await self._client.invoke_procedure(
            'chat.bsky.notification.putPreferences',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ChatBskyNotificationPutPreferences.Response)


class ComNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.atproto = ComAtprotoNamespace(self._client)
        self.germnetwork = ComGermnetworkNamespace(self._client)


class ComAtprotoNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.admin = ComAtprotoAdminNamespace(self._client)
        self.identity = ComAtprotoIdentityNamespace(self._client)
        self.label = ComAtprotoLabelNamespace(self._client)
        self.lexicon = ComAtprotoLexiconNamespace(self._client)
        self.managedspace = ComAtprotoManagedspaceNamespace(self._client)
        self.memberspace = ComAtprotoMemberspaceNamespace(self._client)
        self.moderation = ComAtprotoModerationNamespace(self._client)
        self.repo = ComAtprotoRepoNamespace(self._client)
        self.server = ComAtprotoServerNamespace(self._client)
        self.space = ComAtprotoSpaceNamespace(self._client)
        self.sync = ComAtprotoSyncNamespace(self._client)
        self.temp = ComAtprotoTempNamespace(self._client)


class ComAtprotoAdminNamespace(AsyncNamespaceBase):
    async def delete_account(
        self,
        data: t.Union[models.ComAtprotoAdminDeleteAccount.Data, models.ComAtprotoAdminDeleteAccount.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Delete a user account as an administrator.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoAdminDeleteAccount.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.admin.deleteAccount', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def disable_account_invites(
        self,
        data: t.Union[
            models.ComAtprotoAdminDisableAccountInvites.Data, models.ComAtprotoAdminDisableAccountInvites.DataDict
        ],
        **kwargs: t.Any,
    ) -> bool:
        """Disable an account from receiving new invite codes, but does not invalidate existing codes.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoAdminDisableAccountInvites.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.admin.disableAccountInvites', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def disable_invite_codes(
        self,
        data: t.Optional[
            t.Union[models.ComAtprotoAdminDisableInviteCodes.Data, models.ComAtprotoAdminDisableInviteCodes.DataDict]
        ] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Disable some set of codes and/or all codes associated with a set of users.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoAdminDisableInviteCodes.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.admin.disableInviteCodes', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def enable_account_invites(
        self,
        data: t.Union[
            models.ComAtprotoAdminEnableAccountInvites.Data, models.ComAtprotoAdminEnableAccountInvites.DataDict
        ],
        **kwargs: t.Any,
    ) -> bool:
        """Re-enable an account's ability to receive invite codes.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoAdminEnableAccountInvites.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.admin.enableAccountInvites', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def get_account_info(
        self,
        params: t.Union[models.ComAtprotoAdminGetAccountInfo.Params, models.ComAtprotoAdminGetAccountInfo.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoAdminDefs.AccountView':
        """Get details about an account.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoAdminDefs.AccountView`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoAdminGetAccountInfo.Params)
        response = await self._client.invoke_query(
            'com.atproto.admin.getAccountInfo', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoAdminDefs.AccountView)

    async def get_account_infos(
        self,
        params: t.Union[models.ComAtprotoAdminGetAccountInfos.Params, models.ComAtprotoAdminGetAccountInfos.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoAdminGetAccountInfos.Response':
        """Get details about some accounts.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoAdminGetAccountInfos.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoAdminGetAccountInfos.Params)
        response = await self._client.invoke_query(
            'com.atproto.admin.getAccountInfos', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoAdminGetAccountInfos.Response)

    async def get_invite_codes(
        self,
        params: t.Optional[
            t.Union[models.ComAtprotoAdminGetInviteCodes.Params, models.ComAtprotoAdminGetInviteCodes.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoAdminGetInviteCodes.Response':
        """Get an admin view of invite codes.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoAdminGetInviteCodes.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoAdminGetInviteCodes.Params)
        response = await self._client.invoke_query(
            'com.atproto.admin.getInviteCodes', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoAdminGetInviteCodes.Response)

    async def get_subject_status(
        self,
        params: t.Optional[
            t.Union[models.ComAtprotoAdminGetSubjectStatus.Params, models.ComAtprotoAdminGetSubjectStatus.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoAdminGetSubjectStatus.Response':
        """Get the service-specific admin status of a subject (account, record, or blob).

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoAdminGetSubjectStatus.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoAdminGetSubjectStatus.Params)
        response = await self._client.invoke_query(
            'com.atproto.admin.getSubjectStatus', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoAdminGetSubjectStatus.Response)

    async def search_accounts(
        self,
        params: t.Optional[
            t.Union[models.ComAtprotoAdminSearchAccounts.Params, models.ComAtprotoAdminSearchAccounts.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoAdminSearchAccounts.Response':
        """Get list of accounts that matches your search query.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoAdminSearchAccounts.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoAdminSearchAccounts.Params)
        response = await self._client.invoke_query(
            'com.atproto.admin.searchAccounts', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoAdminSearchAccounts.Response)

    async def send_email(
        self,
        data: t.Union[models.ComAtprotoAdminSendEmail.Data, models.ComAtprotoAdminSendEmail.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoAdminSendEmail.Response':
        """Send email to a user's account email address.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoAdminSendEmail.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoAdminSendEmail.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.admin.sendEmail',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoAdminSendEmail.Response)

    async def update_account_email(
        self,
        data: t.Union[models.ComAtprotoAdminUpdateAccountEmail.Data, models.ComAtprotoAdminUpdateAccountEmail.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Administrative action to update an account's email.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoAdminUpdateAccountEmail.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.admin.updateAccountEmail', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def update_account_handle(
        self,
        data: t.Union[
            models.ComAtprotoAdminUpdateAccountHandle.Data, models.ComAtprotoAdminUpdateAccountHandle.DataDict
        ],
        **kwargs: t.Any,
    ) -> bool:
        """Administrative action to update an account's handle.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoAdminUpdateAccountHandle.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.admin.updateAccountHandle', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def update_account_password(
        self,
        data: t.Union[
            models.ComAtprotoAdminUpdateAccountPassword.Data, models.ComAtprotoAdminUpdateAccountPassword.DataDict
        ],
        **kwargs: t.Any,
    ) -> bool:
        """Update the password for a user account as an administrator.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoAdminUpdateAccountPassword.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.admin.updateAccountPassword', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def update_account_signing_key(
        self,
        data: t.Union[
            models.ComAtprotoAdminUpdateAccountSigningKey.Data, models.ComAtprotoAdminUpdateAccountSigningKey.DataDict
        ],
        **kwargs: t.Any,
    ) -> bool:
        """Administrative action to update an account's signing key in their Did document.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoAdminUpdateAccountSigningKey.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.admin.updateAccountSigningKey', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def update_subject_status(
        self,
        data: t.Union[
            models.ComAtprotoAdminUpdateSubjectStatus.Data, models.ComAtprotoAdminUpdateSubjectStatus.DataDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoAdminUpdateSubjectStatus.Response':
        """Update the service-specific admin status of a subject (account, record, or blob).

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoAdminUpdateSubjectStatus.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoAdminUpdateSubjectStatus.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.admin.updateSubjectStatus',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoAdminUpdateSubjectStatus.Response)


class ComAtprotoIdentityNamespace(AsyncNamespaceBase):
    async def get_recommended_did_credentials(
        self, **kwargs: t.Any
    ) -> 'models.ComAtprotoIdentityGetRecommendedDidCredentials.Response':
        """Describe the credentials that should be included in the DID doc of an account that is migrating to this service.

        Args:
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoIdentityGetRecommendedDidCredentials.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_query(
            'com.atproto.identity.getRecommendedDidCredentials', output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoIdentityGetRecommendedDidCredentials.Response)

    async def refresh_identity(
        self,
        data: t.Union[models.ComAtprotoIdentityRefreshIdentity.Data, models.ComAtprotoIdentityRefreshIdentity.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoIdentityDefs.IdentityInfo':
        """Request that the server re-resolve an identity (DID and handle). The server may ignore this request, or require authentication, depending on the role, implementation, and policy of the server.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoIdentityDefs.IdentityInfo`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoIdentityRefreshIdentity.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.identity.refreshIdentity',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoIdentityDefs.IdentityInfo)

    async def request_plc_operation_signature(self, **kwargs: t.Any) -> bool:
        """Request an email with a code to in order to request a signed PLC operation. Requires Auth.

        Args:
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_procedure('com.atproto.identity.requestPlcOperationSignature', **kwargs)
        return get_response_model(response, bool)

    async def resolve_did(
        self,
        params: t.Union[models.ComAtprotoIdentityResolveDid.Params, models.ComAtprotoIdentityResolveDid.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoIdentityResolveDid.Response':
        """Resolves DID to DID document. Does not bi-directionally verify handle.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoIdentityResolveDid.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoIdentityResolveDid.Params)
        response = await self._client.invoke_query(
            'com.atproto.identity.resolveDid', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoIdentityResolveDid.Response)

    async def resolve_handle(
        self,
        params: t.Union[
            models.ComAtprotoIdentityResolveHandle.Params, models.ComAtprotoIdentityResolveHandle.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoIdentityResolveHandle.Response':
        """Resolves an atproto handle (hostname) to a DID. Does not necessarily bi-directionally verify against the the DID document.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoIdentityResolveHandle.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoIdentityResolveHandle.Params)
        response = await self._client.invoke_query(
            'com.atproto.identity.resolveHandle', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoIdentityResolveHandle.Response)

    async def resolve_identity(
        self,
        params: t.Union[
            models.ComAtprotoIdentityResolveIdentity.Params, models.ComAtprotoIdentityResolveIdentity.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoIdentityDefs.IdentityInfo':
        """Resolves an identity (DID or Handle) to a full identity (DID document and verified handle).

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoIdentityDefs.IdentityInfo`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoIdentityResolveIdentity.Params)
        response = await self._client.invoke_query(
            'com.atproto.identity.resolveIdentity', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoIdentityDefs.IdentityInfo)

    async def sign_plc_operation(
        self,
        data: t.Optional[
            t.Union[models.ComAtprotoIdentitySignPlcOperation.Data, models.ComAtprotoIdentitySignPlcOperation.DataDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoIdentitySignPlcOperation.Response':
        """Signs a PLC operation to update some value(s) in the requesting DID's document.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoIdentitySignPlcOperation.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoIdentitySignPlcOperation.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.identity.signPlcOperation',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoIdentitySignPlcOperation.Response)

    async def submit_plc_operation(
        self,
        data: t.Union[
            models.ComAtprotoIdentitySubmitPlcOperation.Data, models.ComAtprotoIdentitySubmitPlcOperation.DataDict
        ],
        **kwargs: t.Any,
    ) -> bool:
        """Validates a PLC operation to ensure that it doesn't violate a service's constraints or get the identity into a bad state, then submits it to the PLC registry.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoIdentitySubmitPlcOperation.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.identity.submitPlcOperation', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def update_handle(
        self,
        data: t.Union[models.ComAtprotoIdentityUpdateHandle.Data, models.ComAtprotoIdentityUpdateHandle.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Updates the current account's handle. Verifies handle validity, and updates did:plc document if necessary. Implemented by PDS, and requires auth.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoIdentityUpdateHandle.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.identity.updateHandle', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class ComAtprotoLabelRecordRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.ComAtprotoLabelRecord.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoLabelRecord.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='com.atproto.label.record', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.ComAtprotoLabelRecord.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.ComAtprotoLabelRecord.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoLabelRecord.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoLabelRecord.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='com.atproto.label.record',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.ComAtprotoLabelRecord.ListRecordsResponse(
            records={
                record.uri: t.cast('models.ComAtprotoLabelRecord.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.ComAtprotoLabelRecord.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoLabelRecord.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoLabelRecord.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='com.atproto.label.record',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.ComAtprotoLabelRecord.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='com.atproto.label.record',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class ComAtprotoLabelNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.record = ComAtprotoLabelRecordRecord(self._client)

    async def query_labels(
        self,
        params: t.Union[models.ComAtprotoLabelQueryLabels.Params, models.ComAtprotoLabelQueryLabels.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoLabelQueryLabels.Response':
        """Find labels relevant to the provided AT-URI patterns. Public endpoint for moderation services, though may return different or additional results with auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoLabelQueryLabels.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoLabelQueryLabels.Params)
        response = await self._client.invoke_query(
            'com.atproto.label.queryLabels', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoLabelQueryLabels.Response)


class ComAtprotoLexiconSchemaRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.ComAtprotoLexiconSchema.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoLexiconSchema.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='com.atproto.lexicon.schema', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.ComAtprotoLexiconSchema.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.ComAtprotoLexiconSchema.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoLexiconSchema.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoLexiconSchema.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='com.atproto.lexicon.schema',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.ComAtprotoLexiconSchema.ListRecordsResponse(
            records={
                record.uri: t.cast('models.ComAtprotoLexiconSchema.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.ComAtprotoLexiconSchema.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoLexiconSchema.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoLexiconSchema.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='com.atproto.lexicon.schema',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.ComAtprotoLexiconSchema.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='com.atproto.lexicon.schema',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class ComAtprotoLexiconNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.schema = ComAtprotoLexiconSchemaRecord(self._client)

    async def resolve_lexicon(
        self,
        params: t.Union[
            models.ComAtprotoLexiconResolveLexicon.Params, models.ComAtprotoLexiconResolveLexicon.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoLexiconResolveLexicon.Response':
        """Resolves an atproto lexicon (NSID) to a schema.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoLexiconResolveLexicon.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoLexiconResolveLexicon.Params)
        response = await self._client.invoke_query(
            'com.atproto.lexicon.resolveLexicon', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoLexiconResolveLexicon.Response)


class ComAtprotoManagedspaceNamespace(AsyncNamespaceBase):
    async def check_access(
        self,
        params: t.Union[
            models.ComAtprotoManagedspaceCheckAccess.Params, models.ComAtprotoManagedspaceCheckAccess.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoManagedspaceCheckAccess.Response':
        """Check an account's read and write access to a managed space. Called by the space host, implemented by the space's managing app. Requires service auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoManagedspaceCheckAccess.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoManagedspaceCheckAccess.Params)
        response = await self._client.invoke_query(
            'com.atproto.managedspace.checkAccess', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoManagedspaceCheckAccess.Response)


class ComAtprotoMemberspaceMemberRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.ComAtprotoMemberspaceMember.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoMemberspaceMember.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='com.atproto.memberspace.member', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.ComAtprotoMemberspaceMember.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.ComAtprotoMemberspaceMember.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoMemberspaceMember.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoMemberspaceMember.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='com.atproto.memberspace.member',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.ComAtprotoMemberspaceMember.ListRecordsResponse(
            records={
                record.uri: t.cast('models.ComAtprotoMemberspaceMember.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.ComAtprotoMemberspaceMember.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoMemberspaceMember.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoMemberspaceMember.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='com.atproto.memberspace.member',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.ComAtprotoMemberspaceMember.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='com.atproto.memberspace.member',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class ComAtprotoMemberspaceNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.member = ComAtprotoMemberspaceMemberRecord(self._client)

    async def list_members(
        self,
        params: t.Union[
            models.ComAtprotoMemberspaceListMembers.Params, models.ComAtprotoMemberspaceListMembers.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoMemberspaceListMembers.Response':
        """List the members of a space with a memberspace policy. Requires auth as the space authority, implemented by PDS.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoMemberspaceListMembers.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoMemberspaceListMembers.Params)
        response = await self._client.invoke_query(
            'com.atproto.memberspace.listMembers', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoMemberspaceListMembers.Response)

    async def put_members(
        self,
        data: t.Union[models.ComAtprotoMemberspacePutMembers.Data, models.ComAtprotoMemberspacePutMembers.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Add members to a space, or update existing members' access, in a single commit. Requires auth as the space authority, implemented by PDS.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoMemberspacePutMembers.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.memberspace.putMembers', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def remove_members(
        self,
        data: t.Union[
            models.ComAtprotoMemberspaceRemoveMembers.Data, models.ComAtprotoMemberspaceRemoveMembers.DataDict
        ],
        **kwargs: t.Any,
    ) -> bool:
        """Remove members from a space in a single commit. DIDs that are not members are ignored. Requires auth as the space authority, implemented by PDS.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoMemberspaceRemoveMembers.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.memberspace.removeMembers', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class ComAtprotoModerationNamespace(AsyncNamespaceBase):
    async def create_report(
        self,
        data: t.Union[models.ComAtprotoModerationCreateReport.Data, models.ComAtprotoModerationCreateReport.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoModerationCreateReport.Response':
        """Submit a moderation report regarding an atproto account or record. Implemented by moderation services (with PDS proxying), and requires auth.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoModerationCreateReport.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoModerationCreateReport.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.moderation.createReport',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoModerationCreateReport.Response)


class ComAtprotoRepoNamespace(AsyncNamespaceBase):
    async def apply_writes(
        self,
        data: t.Union[models.ComAtprotoRepoApplyWrites.Data, models.ComAtprotoRepoApplyWrites.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoRepoApplyWrites.Response':
        """Apply a batch transaction of repository creates, updates, and deletes. Requires auth, implemented by PDS.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoRepoApplyWrites.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoRepoApplyWrites.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.repo.applyWrites',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoRepoApplyWrites.Response)

    async def create_record(
        self,
        data: t.Union[models.ComAtprotoRepoCreateRecord.Data, models.ComAtprotoRepoCreateRecord.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoRepoCreateRecord.Response':
        """Create a single new repository record. Requires auth, implemented by PDS.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoRepoCreateRecord.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoRepoCreateRecord.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)

    async def delete_record(
        self,
        data: t.Union[models.ComAtprotoRepoDeleteRecord.Data, models.ComAtprotoRepoDeleteRecord.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoRepoDeleteRecord.Response':
        """Delete a repository record, or ensure it doesn't exist. Requires auth, implemented by PDS.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoRepoDeleteRecord.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoRepoDeleteRecord.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoRepoDeleteRecord.Response)

    async def describe_repo(
        self,
        params: t.Union[models.ComAtprotoRepoDescribeRepo.Params, models.ComAtprotoRepoDescribeRepo.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoRepoDescribeRepo.Response':
        """Get information about an account and repository, including the list of collections. Does not require auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoRepoDescribeRepo.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoRepoDescribeRepo.Params)
        response = await self._client.invoke_query(
            'com.atproto.repo.describeRepo', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoRepoDescribeRepo.Response)

    async def get_record(
        self,
        params: t.Union[models.ComAtprotoRepoGetRecord.Params, models.ComAtprotoRepoGetRecord.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoRepoGetRecord.Response':
        """Get a single record from a repository. Does not require auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoRepoGetRecord.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoRepoGetRecord.Params)
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoRepoGetRecord.Response)

    async def import_repo(self, data: 'models.ComAtprotoRepoImportRepo.Data', **kwargs: t.Any) -> bool:
        """Import a repo in the form of a CAR file. Requires Content-Length HTTP header to be set.

        Args:
            data: Input data alias.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_procedure(
            'com.atproto.repo.importRepo', data=data, input_encoding='application/vnd.ipld.car', **kwargs
        )
        return get_response_model(response, bool)

    async def list_missing_blobs(
        self,
        params: t.Optional[
            t.Union[models.ComAtprotoRepoListMissingBlobs.Params, models.ComAtprotoRepoListMissingBlobs.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoRepoListMissingBlobs.Response':
        """Returns a list of missing blobs for the requesting account. Intended to be used in the account migration flow.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoRepoListMissingBlobs.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoRepoListMissingBlobs.Params)
        response = await self._client.invoke_query(
            'com.atproto.repo.listMissingBlobs', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoRepoListMissingBlobs.Response)

    async def list_records(
        self,
        params: t.Union[models.ComAtprotoRepoListRecords.Params, models.ComAtprotoRepoListRecords.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoRepoListRecords.Response':
        """List a range of records in a repository, matching a specific collection. Does not require auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoRepoListRecords.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoRepoListRecords.Params)
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoRepoListRecords.Response)

    async def put_record(
        self,
        data: t.Union[models.ComAtprotoRepoPutRecord.Data, models.ComAtprotoRepoPutRecord.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoRepoPutRecord.Response':
        """Write a repository record, creating or updating it as needed. Requires auth, implemented by PDS.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoRepoPutRecord.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoRepoPutRecord.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.repo.putRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoRepoPutRecord.Response)

    async def upload_blob(
        self, data: 'models.ComAtprotoRepoUploadBlob.Data', **kwargs: t.Any
    ) -> 'models.ComAtprotoRepoUploadBlob.Response':
        """Upload a new blob, to be referenced from a repository record. The blob will be deleted if it is not referenced within a time window (eg, minutes). Blob restrictions (mimetype, size, etc) are enforced when the reference is created. Requires auth, implemented by PDS.

        Args:
            data: Input data alias.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoRepoUploadBlob.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_procedure(
            'com.atproto.repo.uploadBlob', data=data, input_encoding='*/*', output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoRepoUploadBlob.Response)


class ComAtprotoServerNamespace(AsyncNamespaceBase):
    async def activate_account(self, **kwargs: t.Any) -> bool:
        """Activates a currently deactivated account. Used to finalize account migration after the account's repo is imported and identity is setup.

        Args:
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_procedure('com.atproto.server.activateAccount', **kwargs)
        return get_response_model(response, bool)

    async def check_account_status(self, **kwargs: t.Any) -> 'models.ComAtprotoServerCheckAccountStatus.Response':
        """Returns the status of an account, especially as pertaining to import or recovery. Can be called many times over the course of an account migration. Requires auth and can only be called pertaining to oneself.

        Args:
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoServerCheckAccountStatus.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_query(
            'com.atproto.server.checkAccountStatus', output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoServerCheckAccountStatus.Response)

    async def confirm_email(
        self,
        data: t.Union[models.ComAtprotoServerConfirmEmail.Data, models.ComAtprotoServerConfirmEmail.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Confirm an email using a token from com.atproto.server.requestEmailConfirmation.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoServerConfirmEmail.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.server.confirmEmail', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def create_account(
        self,
        data: t.Union[models.ComAtprotoServerCreateAccount.Data, models.ComAtprotoServerCreateAccount.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoServerCreateAccount.Response':
        """Create an account. Implemented by PDS.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoServerCreateAccount.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoServerCreateAccount.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.server.createAccount',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoServerCreateAccount.Response)

    async def create_app_password(
        self,
        data: t.Union[models.ComAtprotoServerCreateAppPassword.Data, models.ComAtprotoServerCreateAppPassword.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoServerCreateAppPassword.AppPassword':
        """Create an App Password.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoServerCreateAppPassword.AppPassword`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoServerCreateAppPassword.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.server.createAppPassword',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoServerCreateAppPassword.AppPassword)

    async def create_invite_code(
        self,
        data: t.Union[models.ComAtprotoServerCreateInviteCode.Data, models.ComAtprotoServerCreateInviteCode.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoServerCreateInviteCode.Response':
        """Create an invite code.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoServerCreateInviteCode.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoServerCreateInviteCode.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.server.createInviteCode',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoServerCreateInviteCode.Response)

    async def create_invite_codes(
        self,
        data: t.Union[models.ComAtprotoServerCreateInviteCodes.Data, models.ComAtprotoServerCreateInviteCodes.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoServerCreateInviteCodes.Response':
        """Create invite codes.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoServerCreateInviteCodes.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoServerCreateInviteCodes.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.server.createInviteCodes',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoServerCreateInviteCodes.Response)

    async def create_session(
        self,
        data: t.Union[models.ComAtprotoServerCreateSession.Data, models.ComAtprotoServerCreateSession.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoServerCreateSession.Response':
        """Create an authentication session.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoServerCreateSession.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoServerCreateSession.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.server.createSession',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoServerCreateSession.Response)

    async def deactivate_account(
        self,
        data: t.Optional[
            t.Union[models.ComAtprotoServerDeactivateAccount.Data, models.ComAtprotoServerDeactivateAccount.DataDict]
        ] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Deactivates a currently active account. Stops serving of repo, and future writes to repo until reactivated. Used to finalize account migration with the old host after the account has been activated on the new host.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoServerDeactivateAccount.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.server.deactivateAccount', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def delete_account(
        self,
        data: t.Union[models.ComAtprotoServerDeleteAccount.Data, models.ComAtprotoServerDeleteAccount.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Delete an actor's account with a token and password. Can only be called after requesting a deletion token. Requires auth.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoServerDeleteAccount.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.server.deleteAccount', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def delete_session(self, **kwargs: t.Any) -> bool:
        """Delete the current session. Requires auth using the 'refreshJwt' (not the 'accessJwt').

        Args:
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_procedure('com.atproto.server.deleteSession', **kwargs)
        return get_response_model(response, bool)

    async def describe_server(self, **kwargs: t.Any) -> 'models.ComAtprotoServerDescribeServer.Response':
        """Describes the server's account creation requirements and capabilities. Implemented by PDS.

        Args:
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoServerDescribeServer.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_query(
            'com.atproto.server.describeServer', output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoServerDescribeServer.Response)

    async def get_account_invite_codes(
        self,
        params: t.Optional[
            t.Union[
                models.ComAtprotoServerGetAccountInviteCodes.Params,
                models.ComAtprotoServerGetAccountInviteCodes.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoServerGetAccountInviteCodes.Response':
        """Get all invite codes for the current account. Requires auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoServerGetAccountInviteCodes.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoServerGetAccountInviteCodes.Params)
        response = await self._client.invoke_query(
            'com.atproto.server.getAccountInviteCodes',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoServerGetAccountInviteCodes.Response)

    async def get_service_auth(
        self,
        params: t.Union[models.ComAtprotoServerGetServiceAuth.Params, models.ComAtprotoServerGetServiceAuth.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoServerGetServiceAuth.Response':
        """Get a signed token on behalf of the requesting DID for the requested service.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoServerGetServiceAuth.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoServerGetServiceAuth.Params)
        response = await self._client.invoke_query(
            'com.atproto.server.getServiceAuth', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoServerGetServiceAuth.Response)

    async def get_session(self, **kwargs: t.Any) -> 'models.ComAtprotoServerGetSession.Response':
        """Get information about the current auth session. Requires auth.

        Args:
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoServerGetSession.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_query(
            'com.atproto.server.getSession', output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoServerGetSession.Response)

    async def list_app_passwords(self, **kwargs: t.Any) -> 'models.ComAtprotoServerListAppPasswords.Response':
        """List all App Passwords.

        Args:
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoServerListAppPasswords.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_query(
            'com.atproto.server.listAppPasswords', output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoServerListAppPasswords.Response)

    async def refresh_session(self, **kwargs: t.Any) -> 'models.ComAtprotoServerRefreshSession.Response':
        """Refresh an authentication session. Requires auth using the 'refreshJwt' (not the 'accessJwt').

        Args:
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoServerRefreshSession.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_procedure(
            'com.atproto.server.refreshSession', output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoServerRefreshSession.Response)

    async def request_account_delete(self, **kwargs: t.Any) -> bool:
        """Initiate a user account deletion via email.

        Args:
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_procedure('com.atproto.server.requestAccountDelete', **kwargs)
        return get_response_model(response, bool)

    async def request_email_confirmation(self, **kwargs: t.Any) -> bool:
        """Request an email with a code to confirm ownership of email.

        Args:
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_procedure('com.atproto.server.requestEmailConfirmation', **kwargs)
        return get_response_model(response, bool)

    async def request_email_update(self, **kwargs: t.Any) -> 'models.ComAtprotoServerRequestEmailUpdate.Response':
        """Request a token in order to update email.

        Args:
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoServerRequestEmailUpdate.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_procedure(
            'com.atproto.server.requestEmailUpdate', output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoServerRequestEmailUpdate.Response)

    async def request_password_reset(
        self,
        data: t.Union[
            models.ComAtprotoServerRequestPasswordReset.Data, models.ComAtprotoServerRequestPasswordReset.DataDict
        ],
        **kwargs: t.Any,
    ) -> bool:
        """Initiate a user account password reset via email.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoServerRequestPasswordReset.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.server.requestPasswordReset', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def reserve_kem_key(
        self,
        data: t.Optional[
            t.Union[models.ComAtprotoServerReserveKemKey.Data, models.ComAtprotoServerReserveKemKey.DataDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoServerReserveKemKey.Response':
        """Reserve a KEM key, for use with account creation. Its public key is published as the account's #atproto_kem verification method, which is used to establish shared secrets for spaces. Necessary so that a DID PLC operation can be constructed before the account exists. Counterpart to com.atproto.server.reserveSigningKey. Implemented by PDS.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoServerReserveKemKey.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoServerReserveKemKey.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.server.reserveKemKey',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoServerReserveKemKey.Response)

    async def reserve_signing_key(
        self,
        data: t.Optional[
            t.Union[models.ComAtprotoServerReserveSigningKey.Data, models.ComAtprotoServerReserveSigningKey.DataDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoServerReserveSigningKey.Response':
        """Reserve a repo signing key, for use with account creation. Necessary so that a DID PLC update operation can be constructed during an account migraiton. Public and does not require auth; implemented by PDS. NOTE: this endpoint may change when full account migration is implemented.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoServerReserveSigningKey.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoServerReserveSigningKey.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.server.reserveSigningKey',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoServerReserveSigningKey.Response)

    async def reset_password(
        self,
        data: t.Union[models.ComAtprotoServerResetPassword.Data, models.ComAtprotoServerResetPassword.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Reset a user account password using a token.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoServerResetPassword.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.server.resetPassword', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def revoke_app_password(
        self,
        data: t.Union[models.ComAtprotoServerRevokeAppPassword.Data, models.ComAtprotoServerRevokeAppPassword.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Revoke an App Password by name.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoServerRevokeAppPassword.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.server.revokeAppPassword', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def update_email(
        self,
        data: t.Union[models.ComAtprotoServerUpdateEmail.Data, models.ComAtprotoServerUpdateEmail.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Update an account's email.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoServerUpdateEmail.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.server.updateEmail', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class ComAtprotoSpacePolicyRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.ComAtprotoSpacePolicy.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSpacePolicy.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='com.atproto.space.policy', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.ComAtprotoSpacePolicy.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.ComAtprotoSpacePolicy.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSpacePolicy.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSpacePolicy.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='com.atproto.space.policy',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.ComAtprotoSpacePolicy.ListRecordsResponse(
            records={
                record.uri: t.cast('models.ComAtprotoSpacePolicy.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.ComAtprotoSpacePolicy.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSpacePolicy.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSpacePolicy.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='com.atproto.space.policy',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.ComAtprotoSpacePolicy.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='com.atproto.space.policy',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class ComAtprotoSpaceNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.policy = ComAtprotoSpacePolicyRecord(self._client)

    async def apply_writes(
        self,
        data: t.Union[models.ComAtprotoSpaceApplyWrites.Data, models.ComAtprotoSpaceApplyWrites.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSpaceApplyWrites.Response':
        """Apply a batch transaction of creates, updates, and deletes to a space repo. Requires auth, implemented by PDS.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSpaceApplyWrites.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoSpaceApplyWrites.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.space.applyWrites',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoSpaceApplyWrites.Response)

    async def authorize_space_sync(
        self,
        data: t.Union[models.ComAtprotoSpaceAuthorizeSpaceSync.Data, models.ComAtprotoSpaceAuthorizeSpaceSync.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSpaceAuthorizeSpaceSync.Response':
        """Authorize syncing a space, returning a new credential for reading data across it and the space's current revision, and optionally registering for notifications of updates to it. Depending on the space's policy, a delegation token and/or client attestation may be required. Implemented by the space host.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSpaceAuthorizeSpaceSync.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoSpaceAuthorizeSpaceSync.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.space.authorizeSpaceSync',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoSpaceAuthorizeSpaceSync.Response)

    async def clear_records(
        self,
        data: t.Union[models.ComAtprotoSpaceClearRecords.Data, models.ComAtprotoSpaceClearRecords.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSpaceClearRecords.Response':
        """Delete all records in the authenticated account's space repo. In the space authority's repo, records published from the space's configuration (such as its policy) are kept. Requires auth, implemented by PDS.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSpaceClearRecords.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoSpaceClearRecords.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.space.clearRecords',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoSpaceClearRecords.Response)

    async def confirm_registration(
        self,
        data: t.Union[
            models.ComAtprotoSpaceConfirmRegistration.Data, models.ComAtprotoSpaceConfirmRegistration.DataDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSpaceConfirmRegistration.Response':
        """Confirm a new notification registration. Called by the space host on an endpoint passed to authorizeSpaceSync, before registering it. The syncing service checks that it issued the token for the space, and echoes back the challenge.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSpaceConfirmRegistration.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoSpaceConfirmRegistration.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.space.confirmRegistration',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoSpaceConfirmRegistration.Response)

    async def create_record(
        self,
        data: t.Union[models.ComAtprotoSpaceCreateRecord.Data, models.ComAtprotoSpaceCreateRecord.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSpaceCreateRecord.Response':
        """Create a single new record in a space repo. Requires auth, implemented by PDS.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSpaceCreateRecord.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoSpaceCreateRecord.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.space.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoSpaceCreateRecord.Response)

    async def create_space(
        self,
        data: t.Union[models.ComAtprotoSpaceCreateSpace.Data, models.ComAtprotoSpaceCreateSpace.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSpaceCreateSpace.Response':
        """Create a new space, with the authenticated account as its authority. Requires auth, implemented by PDS.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSpaceCreateSpace.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoSpaceCreateSpace.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.space.createSpace',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoSpaceCreateSpace.Response)

    async def delete_record(
        self,
        data: t.Union[models.ComAtprotoSpaceDeleteRecord.Data, models.ComAtprotoSpaceDeleteRecord.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSpaceDeleteRecord.Response':
        """Delete a record from a space repo, or ensure it doesn't exist. Requires auth, implemented by PDS.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSpaceDeleteRecord.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoSpaceDeleteRecord.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.space.deleteRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoSpaceDeleteRecord.Response)

    async def delete_space(
        self,
        data: t.Union[models.ComAtprotoSpaceDeleteSpace.Data, models.ComAtprotoSpaceDeleteSpace.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Delete a space, along with the authority's space repo. Requires auth as the space authority, implemented by PDS.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoSpaceDeleteSpace.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.space.deleteSpace', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def export_space_meta(
        self,
        params: t.Union[models.ComAtprotoSpaceExportSpaceMeta.Params, models.ComAtprotoSpaceExportSpaceMeta.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSpaceExportSpaceMeta.Response':
        """Export a space's state, such as its policy and member list, as a STAR file for account migration. Requires auth as the space authority, implemented by PDS.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSpaceExportSpaceMeta.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoSpaceExportSpaceMeta.Params)
        response = await self._client.invoke_query(
            'com.atproto.space.exportSpaceMeta',
            params=params_model,
            output_encoding='application/vnd.dasl.star',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoSpaceExportSpaceMeta.Response)

    async def get_blob(
        self,
        params: t.Union[models.ComAtprotoSpaceGetBlob.Params, models.ComAtprotoSpaceGetBlob.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSpaceGetBlob.Response':
        """Get a blob referenced by a record in a space repo. Returns the full blob as originally uploaded. Requires auth as the repo's account or with a space credential; implemented by PDS.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSpaceGetBlob.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoSpaceGetBlob.Params)
        response = await self._client.invoke_query(
            'com.atproto.space.getBlob', params=params_model, output_encoding='*/*', **kwargs
        )
        return get_response_model(response, models.ComAtprotoSpaceGetBlob.Response)

    async def get_delegation_token(
        self,
        params: t.Union[
            models.ComAtprotoSpaceGetDelegationToken.Params, models.ComAtprotoSpaceGetDelegationToken.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSpaceGetDelegationToken.Response':
        """Get a delegation token for a space, to exchange with the space host for a space credential. Requires auth, implemented by PDS.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSpaceGetDelegationToken.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoSpaceGetDelegationToken.Params)
        response = await self._client.invoke_query(
            'com.atproto.space.getDelegationToken', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoSpaceGetDelegationToken.Response)

    async def get_latest_commit(
        self,
        params: t.Union[models.ComAtprotoSpaceGetLatestCommit.Params, models.ComAtprotoSpaceGetLatestCommit.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSpaceGetLatestCommit.Response':
        """Get the current commit of a space repo. Responses are authenticated with a MAC. Requires auth as the repo's account or with a space credential; implemented by PDS.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSpaceGetLatestCommit.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoSpaceGetLatestCommit.Params)
        response = await self._client.invoke_query(
            'com.atproto.space.getLatestCommit', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoSpaceGetLatestCommit.Response)

    async def get_record(
        self,
        params: t.Union[models.ComAtprotoSpaceGetRecord.Params, models.ComAtprotoSpaceGetRecord.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSpaceGetRecord.Response':
        """Get a single record from a space repo. Responses are authenticated with a MAC. Requires auth as the repo's account or with a space credential; implemented by PDS.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSpaceGetRecord.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoSpaceGetRecord.Params)
        response = await self._client.invoke_query(
            'com.atproto.space.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoSpaceGetRecord.Response)

    async def get_repo(
        self,
        params: t.Union[models.ComAtprotoSpaceGetRepo.Params, models.ComAtprotoSpaceGetRepo.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSpaceGetRepo.Response':
        """Download a space repo as a STAR file. Responses are authenticated with a MAC. Requires auth as the repo's account or with a space credential; implemented by PDS.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSpaceGetRepo.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoSpaceGetRepo.Params)
        response = await self._client.invoke_query(
            'com.atproto.space.getRepo', params=params_model, output_encoding='application/vnd.dasl.star', **kwargs
        )
        return get_response_model(response, models.ComAtprotoSpaceGetRepo.Response)

    async def get_space(
        self,
        params: t.Union[models.ComAtprotoSpaceGetSpace.Params, models.ComAtprotoSpaceGetSpace.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSpaceGetSpace.Response':
        """Get a space and its policy. Requires auth as the space authority, implemented by PDS.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSpaceGetSpace.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoSpaceGetSpace.Params)
        response = await self._client.invoke_query(
            'com.atproto.space.getSpace', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoSpaceGetSpace.Response)

    async def import_repo(self, data: 'models.ComAtprotoSpaceImportRepo.Data', **kwargs: t.Any) -> bool:
        """Import the authenticated account's space repo from a STAR file, for account migration. If the account is the space's authority, the space must first be imported with importSpaceMeta. Requires auth, implemented by PDS.

        Args:
            data: Input data alias.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_procedure(
            'com.atproto.space.importRepo', data=data, input_encoding='application/vnd.dasl.star', **kwargs
        )
        return get_response_model(response, bool)

    async def import_space_meta(self, data: 'models.ComAtprotoSpaceImportSpaceMeta.Data', **kwargs: t.Any) -> bool:
        """Import a space's state from an archive produced by exportSpaceMeta, for account migration. Must be called before importing the authority's space repo with importRepo. Requires auth as the space authority, implemented by PDS.

        Args:
            data: Input data alias.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_procedure(
            'com.atproto.space.importSpaceMeta', data=data, input_encoding='application/vnd.dasl.star', **kwargs
        )
        return get_response_model(response, bool)

    async def list_blobs(
        self,
        params: t.Union[models.ComAtprotoSpaceListBlobs.Params, models.ComAtprotoSpaceListBlobs.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSpaceListBlobs.Response':
        """List blob CIDs referenced by records in a space repo. Requires auth as the repo's account or with a space credential; implemented by PDS.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSpaceListBlobs.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoSpaceListBlobs.Params)
        response = await self._client.invoke_query(
            'com.atproto.space.listBlobs', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoSpaceListBlobs.Response)

    async def list_records(
        self,
        params: t.Union[models.ComAtprotoSpaceListRecords.Params, models.ComAtprotoSpaceListRecords.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSpaceListRecords.Response':
        """List records in a space repo, optionally filtered by collection. Requires auth as the repo's account or with a space credential; implemented by PDS.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSpaceListRecords.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoSpaceListRecords.Params)
        response = await self._client.invoke_query(
            'com.atproto.space.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoSpaceListRecords.Response)

    async def list_repo_ops(
        self,
        params: t.Union[models.ComAtprotoSpaceListRepoOps.Params, models.ComAtprotoSpaceListRepoOps.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSpaceListRepoOps.Response':
        """List operations on a space repo after a given revision. Used for incremental sync. Hosts may truncate the log, so use getRepo for a full sync. Responses are authenticated with a MAC. Requires auth as the repo's account or with a space credential; implemented by PDS.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSpaceListRepoOps.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoSpaceListRepoOps.Params)
        response = await self._client.invoke_query(
            'com.atproto.space.listRepoOps', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoSpaceListRepoOps.Response)

    async def list_spaces(
        self,
        params: t.Optional[
            t.Union[models.ComAtprotoSpaceListSpaces.Params, models.ComAtprotoSpaceListSpaces.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSpaceListSpaces.Response':
        """List spaces that the authenticated account has written to or is the authority for. Requires auth, implemented by PDS.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSpaceListSpaces.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoSpaceListSpaces.Params)
        response = await self._client.invoke_query(
            'com.atproto.space.listSpaces', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoSpaceListSpaces.Response)

    async def list_writers(
        self,
        params: t.Union[models.ComAtprotoSpaceListWriters.Params, models.ComAtprotoSpaceListWriters.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSpaceListWriters.Response':
        """List the repos in a space's writer set, with the latest known state of each: its current revision, or its removal from the writer set. Requires a space credential, implemented by the space host.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSpaceListWriters.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoSpaceListWriters.Params)
        response = await self._client.invoke_query(
            'com.atproto.space.listWriters', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoSpaceListWriters.Response)

    async def notify_credentials_revoked(
        self,
        data: t.Union[
            models.ComAtprotoSpaceNotifyCredentialsRevoked.Data, models.ComAtprotoSpaceNotifyCredentialsRevoked.DataDict
        ],
        **kwargs: t.Any,
    ) -> bool:
        """Notify a repo host that space credentials have been revoked. Sent by the space host. Requires service auth, implemented by PDS.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoSpaceNotifyCredentialsRevoked.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.space.notifyCredentialsRevoked', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def notify_repo_update(
        self,
        data: t.Union[models.ComAtprotoSpaceNotifyRepoUpdate.Data, models.ComAtprotoSpaceNotifyRepoUpdate.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Notify the space host that a space repo has been updated. Sent by repo hosts, with service auth.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoSpaceNotifyRepoUpdate.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.space.notifyRepoUpdate', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def notify_space_update(
        self,
        data: t.Union[models.ComAtprotoSpaceNotifySpaceUpdate.Data, models.ComAtprotoSpaceNotifySpaceUpdate.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Notify a syncing service of an update to a space. Sent by the space host to the notification endpoint registered through authorizeSpaceSync.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoSpaceNotifySpaceUpdate.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.space.notifySpaceUpdate', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def put_record(
        self,
        data: t.Union[models.ComAtprotoSpacePutRecord.Data, models.ComAtprotoSpacePutRecord.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSpacePutRecord.Response':
        """Write a record in a space repo, creating or updating it as needed. Requires auth, implemented by PDS.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSpacePutRecord.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoSpacePutRecord.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.space.putRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoSpacePutRecord.Response)

    async def remove_writer(
        self,
        data: t.Union[models.ComAtprotoSpaceRemoveWriter.Data, models.ComAtprotoSpaceRemoveWriter.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Remove an account from a space's writer set, as returned by listWriters. The removal is sent to registered syncers. The account is added back if it makes another authorized write to the space. Does nothing if the account is not in the writer set. Requires auth as the space authority, implemented by PDS.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoSpaceRemoveWriter.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.space.removeWriter', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def update_space(
        self,
        data: t.Union[models.ComAtprotoSpaceUpdateSpace.Data, models.ComAtprotoSpaceUpdateSpace.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Replace the policy of a space. Changing to a different policy type discards state held by the previous policy, such as a member list. Requires auth as the space authority, implemented by PDS.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoSpaceUpdateSpace.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.space.updateSpace', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class ComAtprotoSyncNamespace(AsyncNamespaceBase):
    async def get_blob(
        self,
        params: t.Union[models.ComAtprotoSyncGetBlob.Params, models.ComAtprotoSyncGetBlob.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSyncGetBlob.Response':
        """Get a blob associated with a given account. Returns the full blob as originally uploaded. Does not require auth; implemented by PDS.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSyncGetBlob.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoSyncGetBlob.Params)
        response = await self._client.invoke_query(
            'com.atproto.sync.getBlob', params=params_model, output_encoding='*/*', **kwargs
        )
        return get_response_model(response, models.ComAtprotoSyncGetBlob.Response)

    async def get_blocks(
        self,
        params: t.Union[models.ComAtprotoSyncGetBlocks.Params, models.ComAtprotoSyncGetBlocks.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSyncGetBlocks.Response':
        """Get data blocks from a given repo, by CID. For example, intermediate MST nodes, or records. Does not require auth; implemented by PDS.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSyncGetBlocks.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoSyncGetBlocks.Params)
        response = await self._client.invoke_query(
            'com.atproto.sync.getBlocks', params=params_model, output_encoding='application/vnd.ipld.car', **kwargs
        )
        return get_response_model(response, models.ComAtprotoSyncGetBlocks.Response)

    async def get_checkout(
        self,
        params: t.Union[models.ComAtprotoSyncGetCheckout.Params, models.ComAtprotoSyncGetCheckout.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSyncGetCheckout.Response':
        """DEPRECATED - please use com.atproto.sync.getRepo instead.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSyncGetCheckout.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoSyncGetCheckout.Params)
        response = await self._client.invoke_query(
            'com.atproto.sync.getCheckout', params=params_model, output_encoding='application/vnd.ipld.car', **kwargs
        )
        return get_response_model(response, models.ComAtprotoSyncGetCheckout.Response)

    async def get_head(
        self,
        params: t.Union[models.ComAtprotoSyncGetHead.Params, models.ComAtprotoSyncGetHead.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSyncGetHead.Response':
        """DEPRECATED - please use com.atproto.sync.getLatestCommit instead.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSyncGetHead.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoSyncGetHead.Params)
        response = await self._client.invoke_query(
            'com.atproto.sync.getHead', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoSyncGetHead.Response)

    async def get_host_status(
        self,
        params: t.Union[models.ComAtprotoSyncGetHostStatus.Params, models.ComAtprotoSyncGetHostStatus.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSyncGetHostStatus.Response':
        """Returns information about a specified upstream host, as consumed by the server. Implemented by relays.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSyncGetHostStatus.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoSyncGetHostStatus.Params)
        response = await self._client.invoke_query(
            'com.atproto.sync.getHostStatus', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoSyncGetHostStatus.Response)

    async def get_latest_commit(
        self,
        params: t.Union[models.ComAtprotoSyncGetLatestCommit.Params, models.ComAtprotoSyncGetLatestCommit.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSyncGetLatestCommit.Response':
        """Get the current commit CID & revision of the specified repo. Does not require auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSyncGetLatestCommit.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoSyncGetLatestCommit.Params)
        response = await self._client.invoke_query(
            'com.atproto.sync.getLatestCommit', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoSyncGetLatestCommit.Response)

    async def get_record(
        self,
        params: t.Union[models.ComAtprotoSyncGetRecord.Params, models.ComAtprotoSyncGetRecord.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSyncGetRecord.Response':
        """Get data blocks needed to prove the existence or non-existence of record in the current version of repo. Does not require auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSyncGetRecord.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoSyncGetRecord.Params)
        response = await self._client.invoke_query(
            'com.atproto.sync.getRecord', params=params_model, output_encoding='application/vnd.ipld.car', **kwargs
        )
        return get_response_model(response, models.ComAtprotoSyncGetRecord.Response)

    async def get_repo(
        self,
        params: t.Union[models.ComAtprotoSyncGetRepo.Params, models.ComAtprotoSyncGetRepo.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSyncGetRepo.Response':
        """Download a repository export as CAR file. Optionally only a 'diff' since a previous revision. Does not require auth; implemented by PDS.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSyncGetRepo.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoSyncGetRepo.Params)
        response = await self._client.invoke_query(
            'com.atproto.sync.getRepo', params=params_model, output_encoding='application/vnd.ipld.car', **kwargs
        )
        return get_response_model(response, models.ComAtprotoSyncGetRepo.Response)

    async def get_repo_status(
        self,
        params: t.Union[models.ComAtprotoSyncGetRepoStatus.Params, models.ComAtprotoSyncGetRepoStatus.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSyncGetRepoStatus.Response':
        """Get the hosting status for a repository, on this server. Expected to be implemented by PDS and Relay.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSyncGetRepoStatus.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoSyncGetRepoStatus.Params)
        response = await self._client.invoke_query(
            'com.atproto.sync.getRepoStatus', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoSyncGetRepoStatus.Response)

    async def list_blobs(
        self,
        params: t.Union[models.ComAtprotoSyncListBlobs.Params, models.ComAtprotoSyncListBlobs.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSyncListBlobs.Response':
        """List blob CIDs for an account, since some repo revision. Does not require auth; implemented by PDS.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSyncListBlobs.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoSyncListBlobs.Params)
        response = await self._client.invoke_query(
            'com.atproto.sync.listBlobs', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoSyncListBlobs.Response)

    async def list_hosts(
        self,
        params: t.Optional[
            t.Union[models.ComAtprotoSyncListHosts.Params, models.ComAtprotoSyncListHosts.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSyncListHosts.Response':
        """Enumerates upstream hosts (eg, PDS or relay instances) that this service consumes from. Implemented by relays.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSyncListHosts.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoSyncListHosts.Params)
        response = await self._client.invoke_query(
            'com.atproto.sync.listHosts', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoSyncListHosts.Response)

    async def list_repos(
        self,
        params: t.Optional[
            t.Union[models.ComAtprotoSyncListRepos.Params, models.ComAtprotoSyncListRepos.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSyncListRepos.Response':
        """Enumerates all the DID, rev, and commit CID for all repos hosted by this service. Does not require auth; implemented by PDS and Relay.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSyncListRepos.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoSyncListRepos.Params)
        response = await self._client.invoke_query(
            'com.atproto.sync.listRepos', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoSyncListRepos.Response)

    async def list_repos_by_collection(
        self,
        params: t.Union[
            models.ComAtprotoSyncListReposByCollection.Params, models.ComAtprotoSyncListReposByCollection.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoSyncListReposByCollection.Response':
        """Enumerates all the DIDs which have records with the given collection NSID.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoSyncListReposByCollection.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoSyncListReposByCollection.Params)
        response = await self._client.invoke_query(
            'com.atproto.sync.listReposByCollection', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoSyncListReposByCollection.Response)

    async def notify_of_update(
        self,
        data: t.Union[models.ComAtprotoSyncNotifyOfUpdate.Data, models.ComAtprotoSyncNotifyOfUpdate.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Notify a crawling service of a recent update, and that crawling should resume. Intended use is after a gap between repo stream events caused the crawling service to disconnect. Does not require auth; implemented by Relay. DEPRECATED: just use com.atproto.sync.requestCrawl.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoSyncNotifyOfUpdate.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.sync.notifyOfUpdate', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def request_crawl(
        self,
        data: t.Union[models.ComAtprotoSyncRequestCrawl.Data, models.ComAtprotoSyncRequestCrawl.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Request a service to persistently crawl hosted repos. Expected use is new PDS instances declaring their existence to Relays. Does not require auth.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoSyncRequestCrawl.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.sync.requestCrawl', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class ComAtprotoTempNamespace(AsyncNamespaceBase):
    async def add_reserved_handle(
        self,
        data: t.Union[models.ComAtprotoTempAddReservedHandle.Data, models.ComAtprotoTempAddReservedHandle.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoTempAddReservedHandle.Response':
        """Add a handle to the set of reserved handles.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoTempAddReservedHandle.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoTempAddReservedHandle.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.temp.addReservedHandle',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoTempAddReservedHandle.Response)

    async def check_handle_availability(
        self,
        params: t.Union[
            models.ComAtprotoTempCheckHandleAvailability.Params, models.ComAtprotoTempCheckHandleAvailability.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoTempCheckHandleAvailability.Response':
        """Checks whether the provided handle is available. If the handle is not available, available suggestions will be returned. Optional inputs will be used to generate suggestions.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoTempCheckHandleAvailability.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoTempCheckHandleAvailability.Params)
        response = await self._client.invoke_query(
            'com.atproto.temp.checkHandleAvailability',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ComAtprotoTempCheckHandleAvailability.Response)

    async def check_signup_queue(self, **kwargs: t.Any) -> 'models.ComAtprotoTempCheckSignupQueue.Response':
        """Check accounts location in signup queue.

        Args:
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoTempCheckSignupQueue.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_query(
            'com.atproto.temp.checkSignupQueue', output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoTempCheckSignupQueue.Response)

    async def dereference_scope(
        self,
        params: t.Union[models.ComAtprotoTempDereferenceScope.Params, models.ComAtprotoTempDereferenceScope.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoTempDereferenceScope.Response':
        """Allows finding the oauth permission scope from a reference.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoTempDereferenceScope.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoTempDereferenceScope.Params)
        response = await self._client.invoke_query(
            'com.atproto.temp.dereferenceScope', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoTempDereferenceScope.Response)

    async def fetch_labels(
        self,
        params: t.Optional[
            t.Union[models.ComAtprotoTempFetchLabels.Params, models.ComAtprotoTempFetchLabels.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ComAtprotoTempFetchLabels.Response':
        """DEPRECATED: use queryLabels or subscribeLabels instead -- Fetch all labels from a labeler created after a certain date.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComAtprotoTempFetchLabels.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ComAtprotoTempFetchLabels.Params)
        response = await self._client.invoke_query(
            'com.atproto.temp.fetchLabels', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ComAtprotoTempFetchLabels.Response)

    async def request_phone_verification(
        self,
        data: t.Union[
            models.ComAtprotoTempRequestPhoneVerification.Data, models.ComAtprotoTempRequestPhoneVerification.DataDict
        ],
        **kwargs: t.Any,
    ) -> bool:
        """Request a verification code to be sent to the supplied phone number.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoTempRequestPhoneVerification.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.temp.requestPhoneVerification', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def revoke_account_credentials(
        self,
        data: t.Union[
            models.ComAtprotoTempRevokeAccountCredentials.Data, models.ComAtprotoTempRevokeAccountCredentials.DataDict
        ],
        **kwargs: t.Any,
    ) -> bool:
        """Revoke sessions, password, and app passwords associated with account. May be resolved by a password reset.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ComAtprotoTempRevokeAccountCredentials.Data)
        response = await self._client.invoke_procedure(
            'com.atproto.temp.revokeAccountCredentials', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class ComGermnetworkDeclarationRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.ComGermnetworkDeclaration.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComGermnetworkDeclaration.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='com.germnetwork.declaration', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.ComGermnetworkDeclaration.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.ComGermnetworkDeclaration.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.ComGermnetworkDeclaration.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComGermnetworkDeclaration.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='com.germnetwork.declaration',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.ComGermnetworkDeclaration.ListRecordsResponse(
            records={
                record.uri: t.cast('models.ComGermnetworkDeclaration.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.ComGermnetworkDeclaration.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.ComGermnetworkDeclaration.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ComGermnetworkDeclaration.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='com.germnetwork.declaration',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.ComGermnetworkDeclaration.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='com.germnetwork.declaration',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class ComGermnetworkNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.declaration = ComGermnetworkDeclarationRecord(self._client)


class InternalNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.bsky = InternalBskyNamespace(self._client)


class InternalBskyNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.actor = InternalBskyActorNamespace(self._client)
        self.contact = InternalBskyContactNamespace(self._client)
        self.feed = InternalBskyFeedNamespace(self._client)
        self.graph = InternalBskyGraphNamespace(self._client)
        self.identity = InternalBskyIdentityNamespace(self._client)
        self.unspecced = InternalBskyUnspeccedNamespace(self._client)


class InternalBskyActorNamespace(AsyncNamespaceBase):
    async def get_profiles(
        self,
        data: t.Union[models.InternalBskyActorGetProfiles.Data, models.InternalBskyActorGetProfiles.DataDict],
        **kwargs: t.Any,
    ) -> 'models.InternalBskyActorGetProfiles.Response':
        """[NOTE: internal definition, should not be relied on by non-Bluesky services] Get detailed profile views of multiple actors for internal services, hydrating social proof only for the requested subset.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.InternalBskyActorGetProfiles.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.InternalBskyActorGetProfiles.Data)
        response = await self._client.invoke_procedure(
            'internal.bsky.actor.getProfiles',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.InternalBskyActorGetProfiles.Response)


class InternalBskyContactNamespace(AsyncNamespaceBase):
    async def send_notification(
        self,
        data: t.Union[
            models.InternalBskyContactSendNotification.Data, models.InternalBskyContactSendNotification.DataDict
        ],
        **kwargs: t.Any,
    ) -> 'models.InternalBskyContactSendNotification.Response':
        """[NOTE: internal definition, should not be relied on by non-Bluesky services] Send a contact import notification. Requires internal service authentication.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.InternalBskyContactSendNotification.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.InternalBskyContactSendNotification.Data)
        response = await self._client.invoke_procedure(
            'internal.bsky.contact.sendNotification',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.InternalBskyContactSendNotification.Response)


class InternalBskyFeedNamespace(AsyncNamespaceBase):
    async def get_author_feed(
        self,
        data: t.Union[models.InternalBskyFeedGetAuthorFeed.Data, models.InternalBskyFeedGetAuthorFeed.DataDict],
        **kwargs: t.Any,
    ) -> 'models.InternalBskyFeedGetAuthorFeed.Response':
        """[NOTE: internal definition, should not be relied on by non-Bluesky services] Get a view of an actor's author feed (posts and reposts by the author).

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.InternalBskyFeedGetAuthorFeed.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.InternalBskyFeedGetAuthorFeed.Data)
        response = await self._client.invoke_procedure(
            'internal.bsky.feed.getAuthorFeed',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.InternalBskyFeedGetAuthorFeed.Response)

    async def get_post_thread(
        self,
        data: t.Union[models.InternalBskyFeedGetPostThread.Data, models.InternalBskyFeedGetPostThread.DataDict],
        **kwargs: t.Any,
    ) -> 'models.InternalBskyFeedGetPostThread.Response':
        """[NOTE: internal definition, should not be relied on by non-Bluesky services] Get posts in a thread.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.InternalBskyFeedGetPostThread.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.InternalBskyFeedGetPostThread.Data)
        response = await self._client.invoke_procedure(
            'internal.bsky.feed.getPostThread',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.InternalBskyFeedGetPostThread.Response)

    async def get_posts(
        self,
        data: t.Union[models.InternalBskyFeedGetPosts.Data, models.InternalBskyFeedGetPosts.DataDict],
        **kwargs: t.Any,
    ) -> 'models.InternalBskyFeedGetPosts.Response':
        """[NOTE: internal definition, should not be relied on by non-Bluesky services] Get post views for a list of posts by AT-URI for internal services.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.InternalBskyFeedGetPosts.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.InternalBskyFeedGetPosts.Data)
        response = await self._client.invoke_procedure(
            'internal.bsky.feed.getPosts',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.InternalBskyFeedGetPosts.Response)

    async def get_quotes(
        self,
        data: t.Union[models.InternalBskyFeedGetQuotes.Data, models.InternalBskyFeedGetQuotes.DataDict],
        **kwargs: t.Any,
    ) -> 'models.InternalBskyFeedGetQuotes.Response':
        """[NOTE: internal definition, should not be relied on by non-Bluesky services] Get a list of quotes for a given post.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.InternalBskyFeedGetQuotes.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.InternalBskyFeedGetQuotes.Data)
        response = await self._client.invoke_procedure(
            'internal.bsky.feed.getQuotes',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.InternalBskyFeedGetQuotes.Response)


class InternalBskyGraphNamespace(AsyncNamespaceBase):
    async def get_relationships(
        self,
        data: t.Union[models.InternalBskyGraphGetRelationships.Data, models.InternalBskyGraphGetRelationships.DataDict],
        **kwargs: t.Any,
    ) -> 'models.InternalBskyGraphGetRelationships.Response':
        """[NOTE: internal definition, should not be relied on by non-Bluesky services] Enumerate public relationships between one account and a list of other accounts.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.InternalBskyGraphGetRelationships.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.InternalBskyGraphGetRelationships.Data)
        response = await self._client.invoke_procedure(
            'internal.bsky.graph.getRelationships',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.InternalBskyGraphGetRelationships.Response)


class InternalBskyIdentityNamespace(AsyncNamespaceBase):
    async def resolve_handle(
        self,
        data: t.Union[models.InternalBskyIdentityResolveHandle.Data, models.InternalBskyIdentityResolveHandle.DataDict],
        **kwargs: t.Any,
    ) -> 'models.InternalBskyIdentityResolveHandle.Response':
        """[NOTE: internal definition, should not be relied on by non-Bluesky services] Resolve an atproto handle to a DID without requiring bidirectional verification.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.InternalBskyIdentityResolveHandle.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.InternalBskyIdentityResolveHandle.Data)
        response = await self._client.invoke_procedure(
            'internal.bsky.identity.resolveHandle',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.InternalBskyIdentityResolveHandle.Response)


class InternalBskyUnspeccedNamespace(AsyncNamespaceBase):
    async def get_trends(
        self,
        data: t.Optional[
            t.Union[models.InternalBskyUnspeccedGetTrends.Data, models.InternalBskyUnspeccedGetTrends.DataDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.InternalBskyUnspeccedGetTrends.Response':
        """[NOTE: internal definition, should not be relied on by non-Bluesky services] Get the current trends on the network.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.InternalBskyUnspeccedGetTrends.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.InternalBskyUnspeccedGetTrends.Data)
        response = await self._client.invoke_procedure(
            'internal.bsky.unspecced.getTrends',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.InternalBskyUnspeccedGetTrends.Response)


class NetworkNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.bsky = NetworkBskyNamespace(self._client)


class NetworkBskyNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.jetstream = NetworkBskyJetstreamNamespace(self._client)


class NetworkBskyJetstreamNamespace(AsyncNamespaceBase):
    async def get_block(
        self,
        params: t.Union[models.NetworkBskyJetstreamGetBlock.Params, models.NetworkBskyJetstreamGetBlock.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.NetworkBskyJetstreamGetBlock.Response':
        """Download a single block within a sealed segment file by index. Returns the raw zstd-compressed block frame exactly as stored on disk.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.NetworkBskyJetstreamGetBlock.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.NetworkBskyJetstreamGetBlock.Params)
        response = await self._client.invoke_query(
            'network.bsky.jetstream.getBlock', params=params_model, output_encoding='application/octet-stream', **kwargs
        )
        return get_response_model(response, models.NetworkBskyJetstreamGetBlock.Response)

    async def get_segment(
        self,
        params: t.Union[models.NetworkBskyJetstreamGetSegment.Params, models.NetworkBskyJetstreamGetSegment.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.NetworkBskyJetstreamGetSegment.Response':
        """Download a sealed segment file by name.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.NetworkBskyJetstreamGetSegment.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.NetworkBskyJetstreamGetSegment.Params)
        response = await self._client.invoke_query(
            'network.bsky.jetstream.getSegment',
            params=params_model,
            output_encoding='application/octet-stream',
            **kwargs,
        )
        return get_response_model(response, models.NetworkBskyJetstreamGetSegment.Response)

    async def get_zstd_dictionary(
        self,
        params: t.Optional[
            t.Union[
                models.NetworkBskyJetstreamGetZstdDictionary.Params,
                models.NetworkBskyJetstreamGetZstdDictionary.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.NetworkBskyJetstreamGetZstdDictionary.Response':
        """Download the zstd dictionary used by the network.bsky.jetstream.subscribeEvents stream's optional compression scheme. The dictionary is requested by its zstd dictionary ID (the same ID embedded in every compressed frame's header); a client that wants compressed frames first fetches the server's current dictionary, then opts in on the websocket with zstdDictionary=<id>. The response is a raw zstd structured dictionary (RFC 8878 section 5), immutable for a given ID and CDN-cacheable. Servers may retire old dictionaries after retraining; a client holding a retired ID re-fetches without an id parameter to obtain the current one.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.NetworkBskyJetstreamGetZstdDictionary.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.NetworkBskyJetstreamGetZstdDictionary.Params)
        response = await self._client.invoke_query(
            'network.bsky.jetstream.getZstdDictionary',
            params=params_model,
            output_encoding='application/octet-stream',
            **kwargs,
        )
        return get_response_model(response, models.NetworkBskyJetstreamGetZstdDictionary.Response)

    async def list_segments(
        self,
        params: t.Optional[
            t.Union[models.NetworkBskyJetstreamListSegments.Params, models.NetworkBskyJetstreamListSegments.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.NetworkBskyJetstreamListSegments.Response':
        """Enumerate sealed segment files available for download, in ascending index order.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.NetworkBskyJetstreamListSegments.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.NetworkBskyJetstreamListSegments.Params)
        response = await self._client.invoke_query(
            'network.bsky.jetstream.listSegments', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.NetworkBskyJetstreamListSegments.Response)

    async def plan_snapshot(
        self,
        data: t.Optional[
            t.Union[models.NetworkBskyJetstreamPlanSnapshot.Data, models.NetworkBskyJetstreamPlanSnapshot.DataDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.NetworkBskyJetstreamPlanSnapshot.Response':
        """Build a download plan for the desired data pattern. The plan lists whole segments or block ranges that might contain events for the requested kinds, DIDs, and collections.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.NetworkBskyJetstreamPlanSnapshot.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.NetworkBskyJetstreamPlanSnapshot.Data)
        response = await self._client.invoke_procedure(
            'network.bsky.jetstream.planSnapshot',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.NetworkBskyJetstreamPlanSnapshot.Response)


class PlaceNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.stream = PlaceStreamNamespace(self._client)


class PlaceStreamLivestreamRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.PlaceStreamLivestream.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.PlaceStreamLivestream.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='place.stream.livestream', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.PlaceStreamLivestream.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.PlaceStreamLivestream.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.PlaceStreamLivestream.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.PlaceStreamLivestream.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='place.stream.livestream',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.PlaceStreamLivestream.ListRecordsResponse(
            records={
                record.uri: t.cast('models.PlaceStreamLivestream.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.PlaceStreamLivestream.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.PlaceStreamLivestream.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.PlaceStreamLivestream.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='place.stream.livestream',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.PlaceStreamLivestream.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='place.stream.livestream',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class PlaceStreamNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.chat = PlaceStreamChatNamespace(self._client)
        self.livestream = PlaceStreamLivestreamRecord(self._client)


class PlaceStreamChatPinnedrecordRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.PlaceStreamChatPinnedRecord.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.PlaceStreamChatPinnedRecord.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='place.stream.chat.pinnedRecord', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.PlaceStreamChatPinnedRecord.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.PlaceStreamChatPinnedRecord.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.PlaceStreamChatPinnedRecord.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.PlaceStreamChatPinnedRecord.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='place.stream.chat.pinnedRecord',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.PlaceStreamChatPinnedRecord.ListRecordsResponse(
            records={
                record.uri: t.cast('models.PlaceStreamChatPinnedRecord.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.PlaceStreamChatPinnedRecord.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.PlaceStreamChatPinnedRecord.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.PlaceStreamChatPinnedRecord.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='place.stream.chat.pinnedRecord',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.PlaceStreamChatPinnedRecord.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='place.stream.chat.pinnedRecord',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class PlaceStreamChatProfileRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.PlaceStreamChatProfile.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.PlaceStreamChatProfile.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='place.stream.chat.profile', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.PlaceStreamChatProfile.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.PlaceStreamChatProfile.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.PlaceStreamChatProfile.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.PlaceStreamChatProfile.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='place.stream.chat.profile',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.PlaceStreamChatProfile.ListRecordsResponse(
            records={
                record.uri: t.cast('models.PlaceStreamChatProfile.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.PlaceStreamChatProfile.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.PlaceStreamChatProfile.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.PlaceStreamChatProfile.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='place.stream.chat.profile',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.PlaceStreamChatProfile.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='place.stream.chat.profile',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class PlaceStreamChatNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.pinnedRecord = PlaceStreamChatPinnedrecordRecord(self._client)
        self.profile = PlaceStreamChatProfileRecord(self._client)


class SiteNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.standard = SiteStandardNamespace(self._client)


class SiteStandardDocumentRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.SiteStandardDocument.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SiteStandardDocument.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='site.standard.document', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.SiteStandardDocument.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.SiteStandardDocument.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.SiteStandardDocument.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SiteStandardDocument.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='site.standard.document',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.SiteStandardDocument.ListRecordsResponse(
            records={
                record.uri: t.cast('models.SiteStandardDocument.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.SiteStandardDocument.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.SiteStandardDocument.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SiteStandardDocument.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='site.standard.document',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.SiteStandardDocument.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='site.standard.document',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class SiteStandardPublicationRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.SiteStandardPublication.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SiteStandardPublication.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='site.standard.publication', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.SiteStandardPublication.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.SiteStandardPublication.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.SiteStandardPublication.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SiteStandardPublication.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='site.standard.publication',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.SiteStandardPublication.ListRecordsResponse(
            records={
                record.uri: t.cast('models.SiteStandardPublication.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.SiteStandardPublication.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.SiteStandardPublication.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SiteStandardPublication.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='site.standard.publication',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.SiteStandardPublication.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='site.standard.publication',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class SiteStandardNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.graph = SiteStandardGraphNamespace(self._client)
        self.theme = SiteStandardThemeNamespace(self._client)
        self.document = SiteStandardDocumentRecord(self._client)
        self.publication = SiteStandardPublicationRecord(self._client)


class SiteStandardGraphRecommendRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.SiteStandardGraphRecommend.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SiteStandardGraphRecommend.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='site.standard.graph.recommend', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.SiteStandardGraphRecommend.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.SiteStandardGraphRecommend.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.SiteStandardGraphRecommend.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SiteStandardGraphRecommend.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='site.standard.graph.recommend',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.SiteStandardGraphRecommend.ListRecordsResponse(
            records={
                record.uri: t.cast('models.SiteStandardGraphRecommend.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.SiteStandardGraphRecommend.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.SiteStandardGraphRecommend.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SiteStandardGraphRecommend.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='site.standard.graph.recommend',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.SiteStandardGraphRecommend.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='site.standard.graph.recommend',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class SiteStandardGraphSubscriptionRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.SiteStandardGraphSubscription.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SiteStandardGraphSubscription.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='site.standard.graph.subscription', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.SiteStandardGraphSubscription.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.SiteStandardGraphSubscription.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.SiteStandardGraphSubscription.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SiteStandardGraphSubscription.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='site.standard.graph.subscription',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.SiteStandardGraphSubscription.ListRecordsResponse(
            records={
                record.uri: t.cast('models.SiteStandardGraphSubscription.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.SiteStandardGraphSubscription.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.SiteStandardGraphSubscription.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SiteStandardGraphSubscription.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='site.standard.graph.subscription',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.SiteStandardGraphSubscription.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='site.standard.graph.subscription',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class SiteStandardGraphNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.recommend = SiteStandardGraphRecommendRecord(self._client)
        self.subscription = SiteStandardGraphSubscriptionRecord(self._client)


class SiteStandardThemeBasicRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.SiteStandardThemeBasic.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SiteStandardThemeBasic.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='site.standard.theme.basic', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.SiteStandardThemeBasic.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.SiteStandardThemeBasic.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.SiteStandardThemeBasic.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SiteStandardThemeBasic.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='site.standard.theme.basic',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.SiteStandardThemeBasic.ListRecordsResponse(
            records={
                record.uri: t.cast('models.SiteStandardThemeBasic.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.SiteStandardThemeBasic.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.SiteStandardThemeBasic.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SiteStandardThemeBasic.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='site.standard.theme.basic',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.SiteStandardThemeBasic.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='site.standard.theme.basic',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class SiteStandardThemeNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.basic = SiteStandardThemeBasicRecord(self._client)


class SocialNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.grain = SocialGrainNamespace(self._client)


class SocialGrainFavoriteRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.SocialGrainFavorite.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SocialGrainFavorite.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='social.grain.favorite', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.SocialGrainFavorite.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.SocialGrainFavorite.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.SocialGrainFavorite.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SocialGrainFavorite.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='social.grain.favorite',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.SocialGrainFavorite.ListRecordsResponse(
            records={
                record.uri: t.cast('models.SocialGrainFavorite.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.SocialGrainFavorite.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.SocialGrainFavorite.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SocialGrainFavorite.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='social.grain.favorite',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.SocialGrainFavorite.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='social.grain.favorite',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class SocialGrainGalleryRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.SocialGrainGallery.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SocialGrainGallery.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='social.grain.gallery', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.SocialGrainGallery.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.SocialGrainGallery.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.SocialGrainGallery.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SocialGrainGallery.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='social.grain.gallery',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.SocialGrainGallery.ListRecordsResponse(
            records={
                record.uri: t.cast('models.SocialGrainGallery.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.SocialGrainGallery.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.SocialGrainGallery.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SocialGrainGallery.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='social.grain.gallery',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.SocialGrainGallery.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='social.grain.gallery',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class SocialGrainPhotoRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.SocialGrainPhoto.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SocialGrainPhoto.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='social.grain.photo', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.SocialGrainPhoto.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.SocialGrainPhoto.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.SocialGrainPhoto.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SocialGrainPhoto.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='social.grain.photo',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.SocialGrainPhoto.ListRecordsResponse(
            records={
                record.uri: t.cast('models.SocialGrainPhoto.Record', record.value) for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.SocialGrainPhoto.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.SocialGrainPhoto.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SocialGrainPhoto.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='social.grain.photo',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.SocialGrainPhoto.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='social.grain.photo',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class SocialGrainNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.gallery = SocialGrainGalleryNamespace(self._client)
        self.favorite = SocialGrainFavoriteRecord(self._client)
        self.photo = SocialGrainPhotoRecord(self._client)


class SocialGrainGalleryItemRecord(AsyncRecordBase):
    async def get(
        self, repo: str, rkey: str, cid: t.Optional[str] = None, **kwargs: t.Any
    ) -> 'models.SocialGrainGalleryItem.GetRecordResponse':
        """Get a record.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            cid: The CID of the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SocialGrainGalleryItem.GetRecordResponse`: Get record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoGetRecord.Params(
            collection='social.grain.gallery.item', repo=repo, rkey=rkey, cid=cid
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoGetRecord.Response)
        return models.SocialGrainGalleryItem.GetRecordResponse(
            uri=response_model.uri,
            cid=response_model.cid,
            value=t.cast('models.SocialGrainGalleryItem.Record', response_model.value),
        )

    async def list(
        self,
        repo: str,
        cursor: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        reverse: t.Optional[bool] = None,
        **kwargs: t.Any,
    ) -> 'models.SocialGrainGalleryItem.ListRecordsResponse':
        """List a range of records in a collection.

        Args:
            repo: The repository (DID).
            cursor: The cursor.
            limit: The limit.
            reverse: Whether to reverse the order.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SocialGrainGalleryItem.ListRecordsResponse`: List records response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = models.ComAtprotoRepoListRecords.Params(
            collection='social.grain.gallery.item',
            repo=repo,
            cursor=cursor,
            limit=limit,
            reverse=reverse,
        )
        response = await self._client.invoke_query(
            'com.atproto.repo.listRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        response_model = get_response_model(response, models.ComAtprotoRepoListRecords.Response)
        return models.SocialGrainGalleryItem.ListRecordsResponse(
            records={
                record.uri: t.cast('models.SocialGrainGalleryItem.Record', record.value)
                for record in response_model.records
            },
            cursor=response_model.cursor,
        )

    async def create(
        self,
        repo: str,
        record: 'models.SocialGrainGalleryItem.Record',
        rkey: t.Optional[str] = None,
        swap_commit: t.Optional[str] = None,
        validate: t.Optional[bool] = True,
        **kwargs: t.Any,
    ) -> 'models.SocialGrainGalleryItem.CreateRecordResponse':
        """Create a new record.

        Args:
            repo: The repository (DID).
            record: The record.
            rkey: The record key (TID).
            swap_commit: The swap commit.
            validate: Whether to validate the record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.SocialGrainGalleryItem.CreateRecordResponse`: Create record response.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoCreateRecord.Data(
            collection='social.grain.gallery.item',
            repo=repo,
            record=record,
            rkey=rkey,
            swap_commit=swap_commit,
            validate_=validate,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.createRecord',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        response_model = get_response_model(response, models.ComAtprotoRepoCreateRecord.Response)
        return models.SocialGrainGalleryItem.CreateRecordResponse(uri=response_model.uri, cid=response_model.cid)

    async def delete(
        self,
        repo: str,
        rkey: str,
        swap_commit: t.Optional[str] = None,
        swap_record: t.Optional[str] = None,
        **kwargs: t.Any,
    ) -> bool:
        """Delete a record, or ensure it doesn't exist.

        Args:
            repo: The repository (DID).
            rkey: The record key (TID).
            swap_commit: The swap commit.
            swap_record: The swap record.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = models.ComAtprotoRepoDeleteRecord.Data(
            collection='social.grain.gallery.item',
            repo=repo,
            rkey=rkey,
            swap_commit=swap_commit,
            swap_record=swap_record,
        )
        response = await self._client.invoke_procedure(
            'com.atproto.repo.deleteRecord', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)


class SocialGrainGalleryNamespace(SocialGrainGalleryRecord):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.item = SocialGrainGalleryItemRecord(self._client)


class ToolsNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.ozone = ToolsOzoneNamespace(self._client)


class ToolsOzoneNamespace(AsyncNamespaceBase):
    def __init__(self, client: 'AsyncXrpcClient') -> None:
        super().__init__(client)
        self.communication = ToolsOzoneCommunicationNamespace(self._client)
        self.hosting = ToolsOzoneHostingNamespace(self._client)
        self.inbox = ToolsOzoneInboxNamespace(self._client)
        self.moderation = ToolsOzoneModerationNamespace(self._client)
        self.queue = ToolsOzoneQueueNamespace(self._client)
        self.report = ToolsOzoneReportNamespace(self._client)
        self.safelink = ToolsOzoneSafelinkNamespace(self._client)
        self.server = ToolsOzoneServerNamespace(self._client)
        self.set = ToolsOzoneSetNamespace(self._client)
        self.setting = ToolsOzoneSettingNamespace(self._client)
        self.signature = ToolsOzoneSignatureNamespace(self._client)
        self.team = ToolsOzoneTeamNamespace(self._client)
        self.verification = ToolsOzoneVerificationNamespace(self._client)


class ToolsOzoneCommunicationNamespace(AsyncNamespaceBase):
    async def create_template(
        self,
        data: t.Union[
            models.ToolsOzoneCommunicationCreateTemplate.Data, models.ToolsOzoneCommunicationCreateTemplate.DataDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneCommunicationDefs.TemplateView':
        """Administrative action to create a new, re-usable communication (email for now) template.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneCommunicationDefs.TemplateView`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneCommunicationCreateTemplate.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.communication.createTemplate',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneCommunicationDefs.TemplateView)

    async def delete_template(
        self,
        data: t.Union[
            models.ToolsOzoneCommunicationDeleteTemplate.Data, models.ToolsOzoneCommunicationDeleteTemplate.DataDict
        ],
        **kwargs: t.Any,
    ) -> bool:
        """Delete a communication template.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneCommunicationDeleteTemplate.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.communication.deleteTemplate', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def list_templates(self, **kwargs: t.Any) -> 'models.ToolsOzoneCommunicationListTemplates.Response':
        """Get list of all communication templates.

        Args:
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneCommunicationListTemplates.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_query(
            'tools.ozone.communication.listTemplates', output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneCommunicationListTemplates.Response)

    async def update_template(
        self,
        data: t.Union[
            models.ToolsOzoneCommunicationUpdateTemplate.Data, models.ToolsOzoneCommunicationUpdateTemplate.DataDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneCommunicationDefs.TemplateView':
        """Administrative action to update an existing communication template. Allows passing partial fields to patch specific fields only.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneCommunicationDefs.TemplateView`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneCommunicationUpdateTemplate.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.communication.updateTemplate',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneCommunicationDefs.TemplateView)


class ToolsOzoneHostingNamespace(AsyncNamespaceBase):
    async def get_account_history(
        self,
        params: t.Union[
            models.ToolsOzoneHostingGetAccountHistory.Params, models.ToolsOzoneHostingGetAccountHistory.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneHostingGetAccountHistory.Response':
        """Get account history, e.g. log of updated email addresses or other identity information.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneHostingGetAccountHistory.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneHostingGetAccountHistory.Params)
        response = await self._client.invoke_query(
            'tools.ozone.hosting.getAccountHistory', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneHostingGetAccountHistory.Response)


class ToolsOzoneInboxNamespace(AsyncNamespaceBase):
    async def ack_push_notifications(
        self,
        data: t.Union[
            models.ToolsOzoneInboxAckPushNotifications.Data, models.ToolsOzoneInboxAckPushNotifications.DataDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneInboxAckPushNotifications.Response':
        """Ack push notifications.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneInboxAckPushNotifications.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneInboxAckPushNotifications.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.inbox.ackPushNotifications',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneInboxAckPushNotifications.Response)

    async def appeal_actioned_subject(
        self,
        data: t.Union[
            models.ToolsOzoneInboxAppealActionedSubject.Data, models.ToolsOzoneInboxAppealActionedSubject.DataDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneInboxDefs.SubjectView':
        """Appeal a moderation action affecting the user's account or content.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneInboxDefs.SubjectView`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneInboxAppealActionedSubject.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.inbox.appealActionedSubject',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneInboxDefs.SubjectView)

    async def claim_push_notifications(
        self,
        data: t.Optional[
            t.Union[
                models.ToolsOzoneInboxClaimPushNotifications.Data, models.ToolsOzoneInboxClaimPushNotifications.DataDict
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneInboxClaimPushNotifications.Response':
        """Claim push notifications.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneInboxClaimPushNotifications.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneInboxClaimPushNotifications.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.inbox.claimPushNotifications',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneInboxClaimPushNotifications.Response)

    async def get_account_status(
        self,
        params: t.Optional[
            t.Union[models.ToolsOzoneInboxGetAccountStatus.Params, models.ToolsOzoneInboxGetAccountStatus.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneInboxGetAccountStatus.Response':
        """Get the authenticated account's current standing with this moderation service.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneInboxGetAccountStatus.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneInboxGetAccountStatus.Params)
        response = await self._client.invoke_query(
            'tools.ozone.inbox.getAccountStatus', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneInboxGetAccountStatus.Response)

    async def get_actioned_subject(
        self,
        params: t.Union[
            models.ToolsOzoneInboxGetActionedSubject.Params, models.ToolsOzoneInboxGetActionedSubject.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneInboxDefs.SubjectViewDetail':
        """Get a subject belonging to the authenticated account, including its moderation action history from this moderation service.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneInboxDefs.SubjectViewDetail`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneInboxGetActionedSubject.Params)
        response = await self._client.invoke_query(
            'tools.ozone.inbox.getActionedSubject', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneInboxDefs.SubjectViewDetail)

    async def get_notification_preferences(
        self,
        params: t.Optional[
            t.Union[
                models.ToolsOzoneInboxGetNotificationPreferences.Params,
                models.ToolsOzoneInboxGetNotificationPreferences.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneInboxGetNotificationPreferences.Response':
        """Get moderation push notification preferences for report outcomes, account actions, and labeling. Returns all three categories, defaulting to enabled for an account without saved preferences.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneInboxGetNotificationPreferences.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneInboxGetNotificationPreferences.Params)
        response = await self._client.invoke_query(
            'tools.ozone.inbox.getNotificationPreferences',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneInboxGetNotificationPreferences.Response)

    async def get_push_preference(
        self,
        params: t.Union[
            models.ToolsOzoneInboxGetPushPreference.Params, models.ToolsOzoneInboxGetPushPreference.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneInboxGetPushPreference.Response':
        """Get push preference.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneInboxGetPushPreference.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneInboxGetPushPreference.Params)
        response = await self._client.invoke_query(
            'tools.ozone.inbox.getPushPreference', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneInboxGetPushPreference.Response)

    async def get_report(
        self,
        params: t.Union[models.ToolsOzoneInboxGetReport.Params, models.ToolsOzoneInboxGetReport.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneInboxGetReport.Response':
        """Get a moderation report submitted by the authenticated account to this moderation service.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneInboxGetReport.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneInboxGetReport.Params)
        response = await self._client.invoke_query(
            'tools.ozone.inbox.getReport', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneInboxGetReport.Response)

    async def get_unread_count(
        self,
        params: t.Optional[
            t.Union[models.ToolsOzoneInboxGetUnreadCount.Params, models.ToolsOzoneInboxGetUnreadCount.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneInboxGetUnreadCount.Response':
        """Get unread count.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneInboxGetUnreadCount.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneInboxGetUnreadCount.Params)
        response = await self._client.invoke_query(
            'tools.ozone.inbox.getUnreadCount', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneInboxGetUnreadCount.Response)

    async def list_actioned_subjects(
        self,
        params: t.Optional[
            t.Union[
                models.ToolsOzoneInboxListActionedSubjects.Params, models.ToolsOzoneInboxListActionedSubjects.ParamsDict
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneInboxListActionedSubjects.Response':
        """List subjects belonging to the authenticated account that have moderation actions from this moderation service.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneInboxListActionedSubjects.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneInboxListActionedSubjects.Params)
        response = await self._client.invoke_query(
            'tools.ozone.inbox.listActionedSubjects', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneInboxListActionedSubjects.Response)

    async def list_notifications(
        self,
        params: t.Optional[
            t.Union[models.ToolsOzoneInboxListNotifications.Params, models.ToolsOzoneInboxListNotifications.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneInboxListNotifications.Response':
        """List notifications.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneInboxListNotifications.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneInboxListNotifications.Params)
        response = await self._client.invoke_query(
            'tools.ozone.inbox.listNotifications', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneInboxListNotifications.Response)

    async def list_reports(
        self,
        params: t.Optional[
            t.Union[models.ToolsOzoneInboxListReports.Params, models.ToolsOzoneInboxListReports.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneInboxListReports.Response':
        """List moderation reports submitted by the authenticated account to this moderation service.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneInboxListReports.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneInboxListReports.Params)
        response = await self._client.invoke_query(
            'tools.ozone.inbox.listReports', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneInboxListReports.Response)

    async def put_notification_preferences(
        self,
        data: t.Optional[
            t.Union[
                models.ToolsOzoneInboxPutNotificationPreferences.Data,
                models.ToolsOzoneInboxPutNotificationPreferences.DataDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneInboxPutNotificationPreferences.Response':
        """Update the authenticated account's moderation push notification preferences. Only provided categories are updated; omitted categories retain their values. At least one category must be provided. Returns all three preferences. These preferences do not hide in-app inbox activity.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneInboxPutNotificationPreferences.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneInboxPutNotificationPreferences.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.inbox.putNotificationPreferences',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneInboxPutNotificationPreferences.Response)

    async def update_seen(
        self,
        data: t.Union[models.ToolsOzoneInboxUpdateSeen.Data, models.ToolsOzoneInboxUpdateSeen.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneInboxUpdateSeen.Response':
        """Update seen.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneInboxUpdateSeen.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneInboxUpdateSeen.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.inbox.updateSeen',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneInboxUpdateSeen.Response)


class ToolsOzoneModerationNamespace(AsyncNamespaceBase):
    async def cancel_scheduled_actions(
        self,
        data: t.Union[
            models.ToolsOzoneModerationCancelScheduledActions.Data,
            models.ToolsOzoneModerationCancelScheduledActions.DataDict,
        ],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneModerationCancelScheduledActions.CancellationResults':
        """Cancel all pending scheduled moderation actions for specified subjects.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneModerationCancelScheduledActions.CancellationResults`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneModerationCancelScheduledActions.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.moderation.cancelScheduledActions',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneModerationCancelScheduledActions.CancellationResults)

    async def emit_event(
        self,
        data: t.Union[models.ToolsOzoneModerationEmitEvent.Data, models.ToolsOzoneModerationEmitEvent.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneModerationDefs.ModEventView':
        """Take a moderation action on an actor.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneModerationDefs.ModEventView`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneModerationEmitEvent.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.moderation.emitEvent',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneModerationDefs.ModEventView)

    async def emit_events(
        self,
        data: t.Union[models.ToolsOzoneModerationEmitEvents.Data, models.ToolsOzoneModerationEmitEvents.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneModerationEmitEvents.Response':
        """Take a moderation action on multiple subjects at once. Each subject is processed independently; failures are listed in failedEvents. Only the listed event types are supported.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneModerationEmitEvents.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneModerationEmitEvents.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.moderation.emitEvents',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneModerationEmitEvents.Response)

    async def get_account_preferences(
        self,
        params: t.Union[
            models.ToolsOzoneModerationGetAccountPreferences.Params,
            models.ToolsOzoneModerationGetAccountPreferences.ParamsDict,
        ],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneModerationGetAccountPreferences.Response':
        """Get private preferences for an account. Requires moderator or admin auth.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneModerationGetAccountPreferences.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneModerationGetAccountPreferences.Params)
        response = await self._client.invoke_query(
            'tools.ozone.moderation.getAccountPreferences',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneModerationGetAccountPreferences.Response)

    async def get_account_timeline(
        self,
        params: t.Union[
            models.ToolsOzoneModerationGetAccountTimeline.Params,
            models.ToolsOzoneModerationGetAccountTimeline.ParamsDict,
        ],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneModerationGetAccountTimeline.Response':
        """Get timeline of all available events of an account. This includes moderation events, account history and did history.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneModerationGetAccountTimeline.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneModerationGetAccountTimeline.Params)
        response = await self._client.invoke_query(
            'tools.ozone.moderation.getAccountTimeline',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneModerationGetAccountTimeline.Response)

    async def get_event(
        self,
        params: t.Union[models.ToolsOzoneModerationGetEvent.Params, models.ToolsOzoneModerationGetEvent.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneModerationDefs.ModEventViewDetail':
        """Get details about a moderation event.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneModerationDefs.ModEventViewDetail`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneModerationGetEvent.Params)
        response = await self._client.invoke_query(
            'tools.ozone.moderation.getEvent', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneModerationDefs.ModEventViewDetail)

    async def get_record(
        self,
        params: t.Union[models.ToolsOzoneModerationGetRecord.Params, models.ToolsOzoneModerationGetRecord.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneModerationDefs.RecordViewDetail':
        """Get details about a record.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneModerationDefs.RecordViewDetail`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneModerationGetRecord.Params)
        response = await self._client.invoke_query(
            'tools.ozone.moderation.getRecord', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneModerationDefs.RecordViewDetail)

    async def get_records(
        self,
        params: t.Union[models.ToolsOzoneModerationGetRecords.Params, models.ToolsOzoneModerationGetRecords.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneModerationGetRecords.Response':
        """Get details about some records.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneModerationGetRecords.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneModerationGetRecords.Params)
        response = await self._client.invoke_query(
            'tools.ozone.moderation.getRecords', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneModerationGetRecords.Response)

    async def get_repo(
        self,
        params: t.Union[models.ToolsOzoneModerationGetRepo.Params, models.ToolsOzoneModerationGetRepo.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneModerationDefs.RepoViewDetail':
        """Get details about a repository.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneModerationDefs.RepoViewDetail`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneModerationGetRepo.Params)
        response = await self._client.invoke_query(
            'tools.ozone.moderation.getRepo', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneModerationDefs.RepoViewDetail)

    async def get_reporter_stats(
        self,
        params: t.Union[
            models.ToolsOzoneModerationGetReporterStats.Params, models.ToolsOzoneModerationGetReporterStats.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneModerationGetReporterStats.Response':
        """Get reporter stats for a list of users.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneModerationGetReporterStats.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneModerationGetReporterStats.Params)
        response = await self._client.invoke_query(
            'tools.ozone.moderation.getReporterStats', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneModerationGetReporterStats.Response)

    async def get_repos(
        self,
        params: t.Union[models.ToolsOzoneModerationGetRepos.Params, models.ToolsOzoneModerationGetRepos.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneModerationGetRepos.Response':
        """Get details about some repositories.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneModerationGetRepos.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneModerationGetRepos.Params)
        response = await self._client.invoke_query(
            'tools.ozone.moderation.getRepos', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneModerationGetRepos.Response)

    async def get_subjects(
        self,
        params: t.Union[
            models.ToolsOzoneModerationGetSubjects.Params, models.ToolsOzoneModerationGetSubjects.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneModerationGetSubjects.Response':
        """Get details about subjects.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneModerationGetSubjects.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneModerationGetSubjects.Params)
        response = await self._client.invoke_query(
            'tools.ozone.moderation.getSubjects', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneModerationGetSubjects.Response)

    async def list_scheduled_actions(
        self,
        data: t.Union[
            models.ToolsOzoneModerationListScheduledActions.Data,
            models.ToolsOzoneModerationListScheduledActions.DataDict,
        ],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneModerationListScheduledActions.Response':
        """List scheduled moderation actions with optional filtering.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneModerationListScheduledActions.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneModerationListScheduledActions.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.moderation.listScheduledActions',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneModerationListScheduledActions.Response)

    async def query_events(
        self,
        params: t.Optional[
            t.Union[models.ToolsOzoneModerationQueryEvents.Params, models.ToolsOzoneModerationQueryEvents.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneModerationQueryEvents.Response':
        """List moderation events related to a subject.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneModerationQueryEvents.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneModerationQueryEvents.Params)
        response = await self._client.invoke_query(
            'tools.ozone.moderation.queryEvents', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneModerationQueryEvents.Response)

    async def query_statuses(
        self,
        params: t.Optional[
            t.Union[
                models.ToolsOzoneModerationQueryStatuses.Params, models.ToolsOzoneModerationQueryStatuses.ParamsDict
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneModerationQueryStatuses.Response':
        """View moderation statuses of subjects (record or repo).

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneModerationQueryStatuses.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneModerationQueryStatuses.Params)
        response = await self._client.invoke_query(
            'tools.ozone.moderation.queryStatuses', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneModerationQueryStatuses.Response)

    async def schedule_action(
        self,
        data: t.Union[
            models.ToolsOzoneModerationScheduleAction.Data, models.ToolsOzoneModerationScheduleAction.DataDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneModerationScheduleAction.ScheduledActionResults':
        """Schedule a moderation action to be executed at a future time.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneModerationScheduleAction.ScheduledActionResults`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneModerationScheduleAction.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.moderation.scheduleAction',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneModerationScheduleAction.ScheduledActionResults)

    async def search_repos(
        self,
        params: t.Optional[
            t.Union[models.ToolsOzoneModerationSearchRepos.Params, models.ToolsOzoneModerationSearchRepos.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneModerationSearchRepos.Response':
        """Find repositories based on a search term.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneModerationSearchRepos.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneModerationSearchRepos.Params)
        response = await self._client.invoke_query(
            'tools.ozone.moderation.searchRepos', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneModerationSearchRepos.Response)


class ToolsOzoneQueueNamespace(AsyncNamespaceBase):
    async def assign_moderator(
        self,
        data: t.Union[models.ToolsOzoneQueueAssignModerator.Data, models.ToolsOzoneQueueAssignModerator.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneQueueDefs.AssignmentView':
        """Assign a user to a queue.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneQueueDefs.AssignmentView`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneQueueAssignModerator.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.queue.assignModerator',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneQueueDefs.AssignmentView)

    async def create_queue(
        self,
        data: t.Union[models.ToolsOzoneQueueCreateQueue.Data, models.ToolsOzoneQueueCreateQueue.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneQueueCreateQueue.Response':
        """Create a new moderation queue. A queue with omitted or empty subjectTypes or reportTypes must have reports assigned to it manually via (1) `modTool.meta.queueId` in `tools.ozone.moderation.emitEvent` or (2) `tools.ozone.report.reassignQueue`.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneQueueCreateQueue.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneQueueCreateQueue.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.queue.createQueue',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneQueueCreateQueue.Response)

    async def delete_queue(
        self,
        data: t.Union[models.ToolsOzoneQueueDeleteQueue.Data, models.ToolsOzoneQueueDeleteQueue.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneQueueDeleteQueue.Response':
        """Delete a moderation queue. Optionally migrate reports to another queue.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneQueueDeleteQueue.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneQueueDeleteQueue.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.queue.deleteQueue',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneQueueDeleteQueue.Response)

    async def get_assignments(
        self,
        params: t.Optional[
            t.Union[models.ToolsOzoneQueueGetAssignments.Params, models.ToolsOzoneQueueGetAssignments.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneQueueGetAssignments.Response':
        """Get moderator assignments, optionally filtered by active status, queue, or moderator.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneQueueGetAssignments.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneQueueGetAssignments.Params)
        response = await self._client.invoke_query(
            'tools.ozone.queue.getAssignments', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneQueueGetAssignments.Response)

    async def list_queues(
        self,
        params: t.Optional[
            t.Union[models.ToolsOzoneQueueListQueues.Params, models.ToolsOzoneQueueListQueues.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneQueueListQueues.Response':
        """List all configured moderation queues with statistics.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneQueueListQueues.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneQueueListQueues.Params)
        response = await self._client.invoke_query(
            'tools.ozone.queue.listQueues', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneQueueListQueues.Response)

    async def route_reports(
        self,
        data: t.Union[models.ToolsOzoneQueueRouteReports.Data, models.ToolsOzoneQueueRouteReports.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneQueueRouteReports.Response':
        """Route reports within an ID range to matching queues based.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneQueueRouteReports.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneQueueRouteReports.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.queue.routeReports',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneQueueRouteReports.Response)

    async def unassign_moderator(
        self,
        data: t.Union[models.ToolsOzoneQueueUnassignModerator.Data, models.ToolsOzoneQueueUnassignModerator.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Remove a user's assignment from a queue.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneQueueUnassignModerator.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.queue.unassignModerator', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def update_queue(
        self,
        data: t.Union[models.ToolsOzoneQueueUpdateQueue.Data, models.ToolsOzoneQueueUpdateQueue.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneQueueUpdateQueue.Response':
        """Update queue properties.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneQueueUpdateQueue.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneQueueUpdateQueue.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.queue.updateQueue',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneQueueUpdateQueue.Response)


class ToolsOzoneReportNamespace(AsyncNamespaceBase):
    async def assign_moderator(
        self,
        data: t.Union[models.ToolsOzoneReportAssignModerator.Data, models.ToolsOzoneReportAssignModerator.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneReportDefs.AssignmentView':
        """Assign a report to a user. Defaults to the caller. Admins may assign to any moderator.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneReportDefs.AssignmentView`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneReportAssignModerator.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.report.assignModerator',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneReportDefs.AssignmentView)

    async def close_report(
        self,
        data: t.Union[models.ToolsOzoneReportCloseReport.Data, models.ToolsOzoneReportCloseReport.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneReportCloseReport.Response':
        """Close a report as actioned with provided `actionEventId` or no-action if it is omitted.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneReportCloseReport.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneReportCloseReport.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.report.closeReport',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneReportCloseReport.Response)

    async def close_reports(
        self,
        data: t.Union[models.ToolsOzoneReportCloseReports.Data, models.ToolsOzoneReportCloseReports.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneReportCloseReports.Response':
        """Close eligible reports on a subject matching the given criteria, optionally linking an existing moderation action. Assigned, escalated, and actively assigned reports are excluded unless explicitly targeted by reportId. Reports whose current status does not permit a transition to closed are skipped silently.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneReportCloseReports.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneReportCloseReports.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.report.closeReports',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneReportCloseReports.Response)

    async def create_activity(
        self,
        data: t.Union[models.ToolsOzoneReportCreateActivity.Data, models.ToolsOzoneReportCreateActivity.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneReportCreateActivity.Response':
        """Register an activity on a report. For state-change activity types, validates the transition and updates report.status atomically.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneReportCreateActivity.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneReportCreateActivity.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.report.createActivity',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneReportCreateActivity.Response)

    async def get_assignments(
        self,
        params: t.Optional[
            t.Union[models.ToolsOzoneReportGetAssignments.Params, models.ToolsOzoneReportGetAssignments.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneReportGetAssignments.Response':
        """Get assignments for reports.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneReportGetAssignments.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneReportGetAssignments.Params)
        response = await self._client.invoke_query(
            'tools.ozone.report.getAssignments', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneReportGetAssignments.Response)

    async def get_historical_stats(
        self,
        params: t.Optional[
            t.Union[
                models.ToolsOzoneReportGetHistoricalStats.Params, models.ToolsOzoneReportGetHistoricalStats.ParamsDict
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneReportGetHistoricalStats.Response':
        """Get historical daily report statistics. Returns a paginated list of daily stat snapshots, newest first. Filter by queue, moderator, or report type.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneReportGetHistoricalStats.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneReportGetHistoricalStats.Params)
        response = await self._client.invoke_query(
            'tools.ozone.report.getHistoricalStats', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneReportGetHistoricalStats.Response)

    async def get_latest_report(
        self,
        params: t.Optional[
            t.Union[models.ToolsOzoneReportGetLatestReport.Params, models.ToolsOzoneReportGetLatestReport.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneReportGetLatestReport.Response':
        """Get the most recent report.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneReportGetLatestReport.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneReportGetLatestReport.Params)
        response = await self._client.invoke_query(
            'tools.ozone.report.getLatestReport', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneReportGetLatestReport.Response)

    async def get_live_stats(
        self,
        params: t.Optional[
            t.Union[models.ToolsOzoneReportGetLiveStats.Params, models.ToolsOzoneReportGetLiveStats.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneReportGetLiveStats.Response':
        """Get live report statistics for the current UTC calendar day. Filter by queue, moderator, or report type. Omit all parameters for aggregate stats.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneReportGetLiveStats.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneReportGetLiveStats.Params)
        response = await self._client.invoke_query(
            'tools.ozone.report.getLiveStats', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneReportGetLiveStats.Response)

    async def get_report(
        self,
        params: t.Union[models.ToolsOzoneReportGetReport.Params, models.ToolsOzoneReportGetReport.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneReportDefs.ReportView':
        """Get details about a single moderation report by ID.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneReportDefs.ReportView`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneReportGetReport.Params)
        response = await self._client.invoke_query(
            'tools.ozone.report.getReport', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneReportDefs.ReportView)

    async def get_stat_group_details(
        self,
        params: t.Optional[
            t.Union[
                models.ToolsOzoneReportGetStatGroupDetails.Params, models.ToolsOzoneReportGetStatGroupDetails.ParamsDict
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneReportGetStatGroupDetails.Response':
        """Get additional details for a stat group. Omit all group selectors for aggregate details.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneReportGetStatGroupDetails.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneReportGetStatGroupDetails.Params)
        response = await self._client.invoke_query(
            'tools.ozone.report.getStatGroupDetails', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneReportGetStatGroupDetails.Response)

    async def list_activities(
        self,
        params: t.Union[models.ToolsOzoneReportListActivities.Params, models.ToolsOzoneReportListActivities.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneReportListActivities.Response':
        """List all activities for a report, sorted most-recent-first.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneReportListActivities.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneReportListActivities.Params)
        response = await self._client.invoke_query(
            'tools.ozone.report.listActivities', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneReportListActivities.Response)

    async def query_activities(
        self,
        params: t.Optional[
            t.Union[models.ToolsOzoneReportQueryActivities.Params, models.ToolsOzoneReportQueryActivities.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneReportQueryActivities.Response':
        """Query report activities across all reports, ordered by createdAt. Used by downstream pollers; for per-report activity history use listActivities.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneReportQueryActivities.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneReportQueryActivities.Params)
        response = await self._client.invoke_query(
            'tools.ozone.report.queryActivities', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneReportQueryActivities.Response)

    async def query_moderator_activity(
        self,
        params: t.Union[
            models.ToolsOzoneReportQueryModeratorActivity.Params,
            models.ToolsOzoneReportQueryModeratorActivity.ParamsDict,
        ],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneReportQueryModeratorActivity.Response':
        """Read authorized moderator events and report activity in one chronological history.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneReportQueryModeratorActivity.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneReportQueryModeratorActivity.Params)
        response = await self._client.invoke_query(
            'tools.ozone.report.queryModeratorActivity',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneReportQueryModeratorActivity.Response)

    async def query_reports(
        self,
        params: t.Union[models.ToolsOzoneReportQueryReports.Params, models.ToolsOzoneReportQueryReports.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneReportQueryReports.Response':
        """View moderation reports. Reports are individual instances of content being reported, as opposed to subject statuses which aggregate reports at the subject level.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneReportQueryReports.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneReportQueryReports.Params)
        response = await self._client.invoke_query(
            'tools.ozone.report.queryReports', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneReportQueryReports.Response)

    async def reassign_queue(
        self,
        data: t.Union[models.ToolsOzoneReportReassignQueue.Data, models.ToolsOzoneReportReassignQueue.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneReportReassignQueue.Response':
        """Manually reassign a report to a different queue (or unassign it). Records a queueActivity entry on the report.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneReportReassignQueue.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneReportReassignQueue.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.report.reassignQueue',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneReportReassignQueue.Response)

    async def refresh_stats(
        self,
        data: t.Union[models.ToolsOzoneReportRefreshStats.Data, models.ToolsOzoneReportRefreshStats.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneReportRefreshStats.Response':
        """Recompute report statistics for a date range.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneReportRefreshStats.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneReportRefreshStats.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.report.refreshStats',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneReportRefreshStats.Response)

    async def unassign_moderator(
        self,
        data: t.Union[models.ToolsOzoneReportUnassignModerator.Data, models.ToolsOzoneReportUnassignModerator.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneReportDefs.AssignmentView':
        """Remove report assignment.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneReportDefs.AssignmentView`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneReportUnassignModerator.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.report.unassignModerator',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneReportDefs.AssignmentView)


class ToolsOzoneSafelinkNamespace(AsyncNamespaceBase):
    async def add_rule(
        self,
        data: t.Union[models.ToolsOzoneSafelinkAddRule.Data, models.ToolsOzoneSafelinkAddRule.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneSafelinkDefs.Event':
        """Add a new URL safety rule.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneSafelinkDefs.Event`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneSafelinkAddRule.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.safelink.addRule',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneSafelinkDefs.Event)

    async def query_events(
        self,
        data: t.Optional[
            t.Union[models.ToolsOzoneSafelinkQueryEvents.Data, models.ToolsOzoneSafelinkQueryEvents.DataDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneSafelinkQueryEvents.Response':
        """Query URL safety audit events.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneSafelinkQueryEvents.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneSafelinkQueryEvents.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.safelink.queryEvents',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneSafelinkQueryEvents.Response)

    async def query_rules(
        self,
        data: t.Optional[
            t.Union[models.ToolsOzoneSafelinkQueryRules.Data, models.ToolsOzoneSafelinkQueryRules.DataDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneSafelinkQueryRules.Response':
        """Query URL safety rules.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneSafelinkQueryRules.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneSafelinkQueryRules.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.safelink.queryRules',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneSafelinkQueryRules.Response)

    async def remove_rule(
        self,
        data: t.Union[models.ToolsOzoneSafelinkRemoveRule.Data, models.ToolsOzoneSafelinkRemoveRule.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneSafelinkDefs.Event':
        """Remove an existing URL safety rule.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneSafelinkDefs.Event`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneSafelinkRemoveRule.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.safelink.removeRule',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneSafelinkDefs.Event)

    async def sync_source(
        self,
        data: t.Union[models.ToolsOzoneSafelinkSyncSource.Data, models.ToolsOzoneSafelinkSyncSource.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneSafelinkSyncSource.Response':
        """Replace stored rules for one source from a complete snapshot. Existing rules owned by another source remain unchanged.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneSafelinkSyncSource.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneSafelinkSyncSource.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.safelink.syncSource',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneSafelinkSyncSource.Response)

    async def update_rule(
        self,
        data: t.Union[models.ToolsOzoneSafelinkUpdateRule.Data, models.ToolsOzoneSafelinkUpdateRule.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneSafelinkDefs.Event':
        """Update an existing URL safety rule.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneSafelinkDefs.Event`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneSafelinkUpdateRule.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.safelink.updateRule',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneSafelinkDefs.Event)


class ToolsOzoneServerNamespace(AsyncNamespaceBase):
    async def get_capabilities(self, **kwargs: t.Any) -> 'models.ToolsOzoneServerGetCapabilities.Response':
        """Get capabilities.

        Args:
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneServerGetCapabilities.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_query(
            'tools.ozone.server.getCapabilities', output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneServerGetCapabilities.Response)

    async def get_config(self, **kwargs: t.Any) -> 'models.ToolsOzoneServerGetConfig.Response':
        """Get details about ozone's server configuration.

        Args:
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneServerGetConfig.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        response = await self._client.invoke_query(
            'tools.ozone.server.getConfig', output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneServerGetConfig.Response)


class ToolsOzoneSetNamespace(AsyncNamespaceBase):
    async def add_values(
        self, data: t.Union[models.ToolsOzoneSetAddValues.Data, models.ToolsOzoneSetAddValues.DataDict], **kwargs: t.Any
    ) -> bool:
        """Add values to a specific set. Attempting to add values to a set that does not exist will result in an error.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneSetAddValues.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.set.addValues', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def delete_set(
        self, data: t.Union[models.ToolsOzoneSetDeleteSet.Data, models.ToolsOzoneSetDeleteSet.DataDict], **kwargs: t.Any
    ) -> 'models.ToolsOzoneSetDeleteSet.Response':
        """Delete an entire set. Attempting to delete a set that does not exist will result in an error.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneSetDeleteSet.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneSetDeleteSet.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.set.deleteSet',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneSetDeleteSet.Response)

    async def delete_values(
        self,
        data: t.Union[models.ToolsOzoneSetDeleteValues.Data, models.ToolsOzoneSetDeleteValues.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Delete values from a specific set. Attempting to delete values that are not in the set will not result in an error.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneSetDeleteValues.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.set.deleteValues', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def get_values(
        self,
        params: t.Union[models.ToolsOzoneSetGetValues.Params, models.ToolsOzoneSetGetValues.ParamsDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneSetGetValues.Response':
        """Get a specific set and its values.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneSetGetValues.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneSetGetValues.Params)
        response = await self._client.invoke_query(
            'tools.ozone.set.getValues', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneSetGetValues.Response)

    async def query_sets(
        self,
        params: t.Optional[
            t.Union[models.ToolsOzoneSetQuerySets.Params, models.ToolsOzoneSetQuerySets.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneSetQuerySets.Response':
        """Query available sets.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneSetQuerySets.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneSetQuerySets.Params)
        response = await self._client.invoke_query(
            'tools.ozone.set.querySets', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneSetQuerySets.Response)

    async def upsert_set(
        self, data: models.ToolsOzoneSetDefs.Set, **kwargs: t.Any
    ) -> 'models.ToolsOzoneSetDefs.SetView':
        """Create or update set metadata.

        Args:
            data: Input data (reference).
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneSetDefs.SetView`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneSetDefs.Set)
        response = await self._client.invoke_procedure(
            'tools.ozone.set.upsertSet',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneSetDefs.SetView)


class ToolsOzoneSettingNamespace(AsyncNamespaceBase):
    async def list_options(
        self,
        params: t.Optional[
            t.Union[models.ToolsOzoneSettingListOptions.Params, models.ToolsOzoneSettingListOptions.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneSettingListOptions.Response':
        """List settings with optional filtering.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneSettingListOptions.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneSettingListOptions.Params)
        response = await self._client.invoke_query(
            'tools.ozone.setting.listOptions', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneSettingListOptions.Response)

    async def remove_options(
        self,
        data: t.Union[models.ToolsOzoneSettingRemoveOptions.Data, models.ToolsOzoneSettingRemoveOptions.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneSettingRemoveOptions.Response':
        """Delete settings by key.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneSettingRemoveOptions.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneSettingRemoveOptions.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.setting.removeOptions',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneSettingRemoveOptions.Response)

    async def upsert_option(
        self,
        data: t.Union[models.ToolsOzoneSettingUpsertOption.Data, models.ToolsOzoneSettingUpsertOption.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneSettingUpsertOption.Response':
        """Create or update setting option.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneSettingUpsertOption.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneSettingUpsertOption.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.setting.upsertOption',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneSettingUpsertOption.Response)


class ToolsOzoneSignatureNamespace(AsyncNamespaceBase):
    async def find_correlation(
        self,
        params: t.Union[
            models.ToolsOzoneSignatureFindCorrelation.Params, models.ToolsOzoneSignatureFindCorrelation.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneSignatureFindCorrelation.Response':
        """Find all correlated threat signatures between 2 or more accounts.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneSignatureFindCorrelation.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneSignatureFindCorrelation.Params)
        response = await self._client.invoke_query(
            'tools.ozone.signature.findCorrelation', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneSignatureFindCorrelation.Response)

    async def find_related_accounts(
        self,
        params: t.Union[
            models.ToolsOzoneSignatureFindRelatedAccounts.Params,
            models.ToolsOzoneSignatureFindRelatedAccounts.ParamsDict,
        ],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneSignatureFindRelatedAccounts.Response':
        """Get accounts that share some matching threat signatures with the root account.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneSignatureFindRelatedAccounts.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneSignatureFindRelatedAccounts.Params)
        response = await self._client.invoke_query(
            'tools.ozone.signature.findRelatedAccounts',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneSignatureFindRelatedAccounts.Response)

    async def search_accounts(
        self,
        params: t.Union[
            models.ToolsOzoneSignatureSearchAccounts.Params, models.ToolsOzoneSignatureSearchAccounts.ParamsDict
        ],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneSignatureSearchAccounts.Response':
        """Search for accounts that match one or more threat signature values.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneSignatureSearchAccounts.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneSignatureSearchAccounts.Params)
        response = await self._client.invoke_query(
            'tools.ozone.signature.searchAccounts', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneSignatureSearchAccounts.Response)


class ToolsOzoneTeamNamespace(AsyncNamespaceBase):
    async def add_member(
        self,
        data: t.Union[models.ToolsOzoneTeamAddMember.Data, models.ToolsOzoneTeamAddMember.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneTeamDefs.Member':
        """Add a member to the ozone team. Requires admin role.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneTeamDefs.Member`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneTeamAddMember.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.team.addMember',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneTeamDefs.Member)

    async def delete_member(
        self,
        data: t.Union[models.ToolsOzoneTeamDeleteMember.Data, models.ToolsOzoneTeamDeleteMember.DataDict],
        **kwargs: t.Any,
    ) -> bool:
        """Delete a member from ozone team. Requires admin role.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneTeamDeleteMember.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.team.deleteMember', data=data_model, input_encoding='application/json', **kwargs
        )
        return get_response_model(response, bool)

    async def list_members(
        self,
        params: t.Optional[
            t.Union[models.ToolsOzoneTeamListMembers.Params, models.ToolsOzoneTeamListMembers.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneTeamListMembers.Response':
        """List all members with access to the ozone service.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneTeamListMembers.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneTeamListMembers.Params)
        response = await self._client.invoke_query(
            'tools.ozone.team.listMembers', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneTeamListMembers.Response)

    async def list_online_members(
        self,
        params: t.Optional[
            t.Union[models.ToolsOzoneTeamListOnlineMembers.Params, models.ToolsOzoneTeamListOnlineMembers.ParamsDict]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneTeamListOnlineMembers.Response':
        """List recent active team members, ordered by latest activity.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneTeamListOnlineMembers.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneTeamListOnlineMembers.Params)
        response = await self._client.invoke_query(
            'tools.ozone.team.listOnlineMembers', params=params_model, output_encoding='application/json', **kwargs
        )
        return get_response_model(response, models.ToolsOzoneTeamListOnlineMembers.Response)

    async def update_member(
        self,
        data: t.Union[models.ToolsOzoneTeamUpdateMember.Data, models.ToolsOzoneTeamUpdateMember.DataDict],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneTeamDefs.Member':
        """Update a member in the ozone service. Requires admin role.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneTeamDefs.Member`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneTeamUpdateMember.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.team.updateMember',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneTeamDefs.Member)


class ToolsOzoneVerificationNamespace(AsyncNamespaceBase):
    async def grant_verifications(
        self,
        data: t.Union[
            models.ToolsOzoneVerificationGrantVerifications.Data,
            models.ToolsOzoneVerificationGrantVerifications.DataDict,
        ],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneVerificationGrantVerifications.Response':
        """Grant verifications to multiple subjects. Allows batch processing of up to 100 verifications at once.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneVerificationGrantVerifications.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneVerificationGrantVerifications.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.verification.grantVerifications',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneVerificationGrantVerifications.Response)

    async def list_verifications(
        self,
        params: t.Optional[
            t.Union[
                models.ToolsOzoneVerificationListVerifications.Params,
                models.ToolsOzoneVerificationListVerifications.ParamsDict,
            ]
        ] = None,
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneVerificationListVerifications.Response':
        """List verifications.

        Args:
            params: Parameters.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneVerificationListVerifications.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        params_model = get_or_create(params, models.ToolsOzoneVerificationListVerifications.Params)
        response = await self._client.invoke_query(
            'tools.ozone.verification.listVerifications',
            params=params_model,
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneVerificationListVerifications.Response)

    async def revoke_verifications(
        self,
        data: t.Union[
            models.ToolsOzoneVerificationRevokeVerifications.Data,
            models.ToolsOzoneVerificationRevokeVerifications.DataDict,
        ],
        **kwargs: t.Any,
    ) -> 'models.ToolsOzoneVerificationRevokeVerifications.Response':
        """Revoke previously granted verifications in batches of up to 100.

        Args:
            data: Input data.
            **kwargs: Arbitrary arguments to HTTP request.

        Returns:
            :obj:`models.ToolsOzoneVerificationRevokeVerifications.Response`: Output model.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        data_model = get_or_create(data, models.ToolsOzoneVerificationRevokeVerifications.Data)
        response = await self._client.invoke_procedure(
            'tools.ozone.verification.revokeVerifications',
            data=data_model,
            input_encoding='application/json',
            output_encoding='application/json',
            **kwargs,
        )
        return get_response_model(response, models.ToolsOzoneVerificationRevokeVerifications.Response)
