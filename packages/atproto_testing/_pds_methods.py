"""Methods that the in-memory PDS serves."""

import re
import secrets
import typing as t
from dataclasses import replace

from atproto_client import models
from atproto_client.models.data_model import to_data_model_json
from atproto_client.models.dot_dict import DotDict
from atproto_core.cid import CID
from atproto_repo import CommitDiff, CreateRecord, DeleteRecord, UpdateRecord, Write
from atproto_server import Context, Reply
from atproto_server.auth import NO_AUTH, Auth
from atproto_server.exceptions import AuthRequiredError, ForbiddenError, InvalidRequestError
from atproto_server.routing import Limits
from pydantic_core import from_json

from atproto_testing._blobs import Blob
from atproto_testing._records import ValidationStatus, parse_cid, read_record
from atproto_testing._repository import Repository, StoredRecord
from atproto_testing._state import PdsState
from atproto_testing.sessions import Account, SessionAuth, Token

CreateAccount = t.Callable[[str, str, t.Optional[str]], Account]

_ApplyWrites = models.ComAtprotoRepoApplyWrites
_CommitMeta = models.ComAtprotoRepoDefs.CommitMeta

_HANDLE_DOMAIN: t.Final = '.test'
_MIN_HANDLE_NAME: t.Final = 3
_MAX_HANDLE_NAME: t.Final = 18
_MAX_NEW_PASSWORD: t.Final = 256
_MAX_PASSWORD: t.Final = 512
_MAX_WRITES: t.Final = 200
_MAX_WRITE_BODY: t.Final = 1_000_000
_EMAIL_REGEX: t.Final = re.compile(r'[^@\s]+@[^@\s.]+(\.[^@\s.]+)+')

_PROFILE: t.Final = 'app.bsky.actor.profile'
_POST: t.Final = 'app.bsky.feed.post'
_BLOB_HEADERS: t.Final = {
    'x-content-type-options': 'nosniff',
    'content-security-policy': "default-src 'none'; sandbox",
}


class Method(t.NamedTuple):
    """Handler of a lexicon module."""

    module: t.Any
    handler: t.Callable[..., t.Any]
    auth: Auth[t.Any] = NO_AUTH
    limits: t.Optional[Limits] = None


class _PreparedWrite(t.NamedTuple):
    write: t.Union[CreateRecord, UpdateRecord]
    status: t.Optional[ValidationStatus]


def _get_uri(did: str, collection: str, rkey: str) -> str:
    return f'at://{did}/{collection}/{rkey}'


def _to_json_form(record: StoredRecord) -> DotDict:
    return DotDict(from_json(to_data_model_json(DotDict(record.value))))


def _get_meta(diff: CommitDiff) -> _CommitMeta:
    return _CommitMeta(cid=str(diff.cid), rev=diff.commit.rev)


def _get_cid(diff: CommitDiff, write: Write) -> str:
    path = f'{write.collection}/{write.rkey}'
    return next(str(op.cid) for op in diff.ops if op.path == path)


def _check_head(repository: Repository, expected: t.Optional[str]) -> None:
    if expected is not None:
        repository.check_head(parse_cid(expected))


def _check_swap(expected: t.Optional[str], current: t.Optional[CID]) -> None:
    if (None if expected is None else parse_cid(expected)) != current:
        raise InvalidRequestError(f'Record was at {"null" if current is None else current}', error='InvalidSwap')


def _check_handle(handle: str) -> str:
    name = handle.lower()[: -len(_HANDLE_DOMAIN)]
    if '.' in name:
        raise InvalidRequestError('Invalid characters in handle', error='InvalidHandle')
    if len(name) < _MIN_HANDLE_NAME:
        raise InvalidRequestError('Handle too short', error='InvalidHandle')
    if len(name) > _MAX_HANDLE_NAME:
        raise InvalidRequestError('Handle too long', error='InvalidHandle')

    return handle.lower()


def _is_local_handle(handle: str) -> bool:
    return handle.lower().endswith(_HANDLE_DOMAIN)


class _Methods:
    def __init__(self, state: PdsState, create_account: CreateAccount, limits: Limits) -> None:
        self._state = state
        self._create_account = create_account
        self._limits = limits

    def _find_active(self, identifier: str) -> t.Optional[Account]:
        account = self._state.find_account(identifier)
        return None if account is None or account.status is not None else account

    def _get_account(self, identifier: str) -> Account:
        account = self._state.find_account(identifier)
        if account is None:
            raise ForbiddenError('Account not found', error='AccountNotFound')
        if account.status == 'takendown':
            raise AuthRequiredError('Account has been taken down', error='AccountTakedown')

        return account

    def _get_own_repository(self, repo: str, token: Token) -> Repository:
        account = self._get_account(repo)
        if account.status is not None:
            raise AuthRequiredError('Account is deactivated', error='AccountDeactivated')
        if account.did != token.did:
            raise AuthRequiredError

        return self._state.repositories[account.did]

    def _find_repository(self, identifier: str, token: t.Optional[Token] = None) -> Repository:
        account = self._state.find_account(identifier)
        if account is None:
            raise InvalidRequestError(f'Could not find repo for DID: {identifier}', error='RepoNotFound')

        is_own = token is not None and token.did == account.did
        if account.status == 'takendown' and not is_own:
            raise InvalidRequestError(f'Repo has been takendown: {identifier}', error='RepoTakendown')
        if account.status == 'deactivated' and not is_own:
            raise InvalidRequestError(f'Repo has been deactivated: {identifier}', error='RepoDeactivated')

        return self._state.repositories[account.did]

    def _get_did_doc(self, did: str) -> DotDict:
        return DotDict(self._state.identities.resolver.resolve_without_validation(did) or {})


def _create_missing_user_error(did: str) -> InvalidRequestError:
    return InvalidRequestError(f'Could not find user info for account: {did}')


class _ServerMethods(_Methods):
    def describe_server(self, _: Context[None]) -> models.ComAtprotoServerDescribeServer.Response:
        return models.ComAtprotoServerDescribeServer.Response(
            did=self._state.did,
            available_user_domains=[_HANDLE_DOMAIN],
            invite_code_required=False,
            blob_upload_limit=self._limits.raw_body,
            links=models.ComAtprotoServerDescribeServer.Links(),
            contact=models.ComAtprotoServerDescribeServer.Contact(),
        )

    def create_account(
        self, data: models.ComAtprotoServerCreateAccount.ServerData, _: Context[None]
    ) -> models.ComAtprotoServerCreateAccount.Response:
        if data.plc_op is not None:
            raise InvalidRequestError('Unsupported input: "plcOp"')
        if data.password is not None and len(data.password) > _MAX_NEW_PASSWORD:
            raise InvalidRequestError(f'Password too long. Maximum length is {_MAX_NEW_PASSWORD} characters.')
        if not data.email:
            raise InvalidRequestError('Email is required')
        if not _EMAIL_REGEX.fullmatch(data.email):
            raise InvalidRequestError('This email address is not supported, please use a different email.')
        if not _is_local_handle(data.handle):
            raise InvalidRequestError('Not a supported handle domain', error='UnsupportedDomain')

        handle = _check_handle(data.handle)
        if self._state.is_handle_taken(handle):
            raise InvalidRequestError(f'Handle already taken: {handle}')
        if self._state.find_account(data.email) is not None:
            raise InvalidRequestError(f'Email already taken: {data.email}')
        if data.did is not None:
            raise AuthRequiredError(f'Missing auth to create account with did: {data.did}')

        account = self._create_account(handle, data.password or secrets.token_urlsafe(), data.email)
        access_jwt, refresh_jwt = self._state.sessions.create(account.did)
        return models.ComAtprotoServerCreateAccount.Response(
            did=account.did,
            handle=account.handle,
            access_jwt=access_jwt,
            refresh_jwt=refresh_jwt,
            did_doc=self._get_did_doc(account.did),
        )

    def create_session(
        self, data: models.ComAtprotoServerCreateSession.ServerData, _: Context[None]
    ) -> models.ComAtprotoServerCreateSession.Response:
        if len(data.password) > _MAX_PASSWORD:
            raise AuthRequiredError('Password too long. Consider resetting your password.')

        account = self._state.find_account(data.identifier)
        if account is None or account.password != data.password:
            raise AuthRequiredError('Invalid identifier or password')
        if account.status == 'takendown':
            raise AuthRequiredError('Account has been taken down', error='AccountTakedown')

        access_jwt, refresh_jwt = self._state.sessions.create(account.did)
        return models.ComAtprotoServerCreateSession.Response(
            access_jwt=access_jwt, refresh_jwt=refresh_jwt, **self._describe_session(account)
        )

    def refresh_session(self, ctx: Context[Token]) -> models.ComAtprotoServerRefreshSession.Response:
        account = self._get_session_account(ctx.auth)
        if account.status == 'takendown':
            raise AuthRequiredError('Account has been taken down', error='AccountTakedown')

        access_jwt, refresh_jwt = self._state.sessions.rotate(ctx.auth)
        return models.ComAtprotoServerRefreshSession.Response(
            access_jwt=access_jwt, refresh_jwt=refresh_jwt, **self._describe_session(account)
        )

    def get_session(self, ctx: Context[Token]) -> models.ComAtprotoServerGetSession.Response:
        account = self._get_session_account(ctx.auth)
        if account.status == 'takendown':
            raise _create_missing_user_error(account.did)

        return models.ComAtprotoServerGetSession.Response(**self._describe_session(account))

    def delete_session(self, ctx: Context[Token]) -> None:
        self._state.sessions.revoke(ctx.auth)

    def activate_account(self, ctx: Context[Token]) -> None:
        account = self._state.find_account(ctx.auth.did)
        if account is None or account.status == 'takendown':
            raise InvalidRequestError('user not found', error='AccountNotFound')

        self._state.set_status(account, None)

    def deactivate_account(self, _: models.ComAtprotoServerDeactivateAccount.ServerData, ctx: Context[Token]) -> None:
        account = self._state.find_account(ctx.auth.did)
        if account is None:
            raise InvalidRequestError('Account not found')

        self._state.set_status(account, account.status or 'deactivated')

    def update_handle(self, data: models.ComAtprotoIdentityUpdateHandle.ServerData, ctx: Context[Token]) -> None:
        account = self._get_account(ctx.auth.did)
        if not _is_local_handle(data.handle):
            raise InvalidRequestError('External handle did not resolve to DID')

        handle = _check_handle(data.handle)
        if self._state.is_handle_taken(handle, account):
            raise InvalidRequestError(f'Handle already taken: {handle}', error='HandleNotAvailable')

        self._state.update_handle(account, handle)

    def resolve_handle(
        self, params: models.ComAtprotoIdentityResolveHandle.ServerParams, _: Context[None]
    ) -> models.ComAtprotoIdentityResolveHandle.Response:
        account = self._find_active(params.handle)
        if account is None:
            error = 'HandleNotFound' if _is_local_handle(params.handle) else None
            raise InvalidRequestError('Unable to resolve handle', error=error)

        return models.ComAtprotoIdentityResolveHandle.Response(did=account.did)

    def get_profile(
        self, params: models.AppBskyActorGetProfile.ServerParams, _: Context[None]
    ) -> models.AppBskyActorDefs.ProfileViewDetailed:
        account = self._state.find_account(params.actor)
        if account is None:
            raise InvalidRequestError('Profile not found')
        if account.status == 'takendown':
            raise InvalidRequestError('Account has been suspended', error='AccountTakedown')
        if account.status == 'deactivated':
            raise InvalidRequestError('Account is deactivated', error='AccountDeactivated')

        repository = self._state.repositories[account.did]
        profile = repository.get_record(_PROFILE, 'self')
        value = {} if profile is None else profile.value
        return models.AppBskyActorDefs.ProfileViewDetailed(
            did=account.did,
            handle=account.handle,
            display_name=value.get('displayName'),
            description=value.get('description'),
            posts_count=repository.count_records(_POST),
        )

    def _get_session_account(self, token: Token) -> Account:
        account = self._state.find_account(token.did)
        if account is None:
            raise _create_missing_user_error(token.did)

        return account

    def _describe_session(self, account: Account) -> t.Dict[str, t.Any]:
        return {
            'did': account.did,
            'handle': account.handle,
            'did_doc': self._get_did_doc(account.did),
            'email': account.email,
            'email_confirmed': False,
            'email_auth_factor': False,
            'active': account.status is None,
            'status': account.status,
        }


class _RepoMethods(_Methods):
    def describe_repo(
        self, params: models.ComAtprotoRepoDescribeRepo.ServerParams, _: Context[None]
    ) -> models.ComAtprotoRepoDescribeRepo.Response:
        repository = self._find_repository(params.repo)
        return models.ComAtprotoRepoDescribeRepo.Response(
            did=repository.did,
            handle=self._state.accounts[repository.did].handle,
            did_doc=self._get_did_doc(repository.did),
            collections=repository.collections,
            handle_is_correct=True,
        )

    def get_record(
        self, params: models.ComAtprotoRepoGetRecord.ServerParams, _: Context[None]
    ) -> models.ComAtprotoRepoGetRecord.Response:
        account = self._find_active(params.repo)
        if account is None:
            raise InvalidRequestError('Could not locate record')

        uri = _get_uri(account.did, params.collection, params.rkey)
        record = self._state.repositories[account.did].get_record(params.collection, params.rkey)
        if record is None or (params.cid is not None and str(record.cid) != params.cid):
            raise InvalidRequestError(f'Could not locate record: {uri}', error='RecordNotFound')

        return models.ComAtprotoRepoGetRecord.Response(uri=uri, cid=str(record.cid), value=_to_json_form(record))

    def list_records(
        self, params: models.ComAtprotoRepoListRecords.ServerParams, _: Context[None]
    ) -> models.ComAtprotoRepoListRecords.Response:
        account = self._find_active(params.repo)
        if account is None:
            raise InvalidRequestError(f'Could not find repo: {params.repo}')

        records = self._state.repositories[account.did].list_records(
            params.collection, params.limit, params.cursor, is_reversed=bool(params.reverse)
        )
        return models.ComAtprotoRepoListRecords.Response(
            records=[self._describe_record(account.did, params.collection, record) for record in records],
            cursor=records[-1].rkey if records else None,
        )

    def create_record(
        self, data: models.ComAtprotoRepoCreateRecord.ServerData, ctx: Context[Token]
    ) -> models.ComAtprotoRepoCreateRecord.Response:
        repository = self._get_own_repository(data.repo, ctx.auth)
        prepared = self._prepare(
            CreateRecord,
            repository,
            data.collection,
            data.rkey or repository.create_rkey(),
            data.record,
            data.validate_,
        )
        write = prepared.write

        duplicates: t.List[DeleteRecord] = []
        if data.validate_ is not False:
            duplicates = repository.find_duplicates(data.collection, dict(write.record))
        if any(duplicate.rkey == write.rkey for duplicate in duplicates):
            duplicates = [duplicate for duplicate in duplicates if duplicate.rkey != write.rkey]
            write = UpdateRecord(write.collection, write.rkey, write.record)

        _check_head(repository, data.swap_commit)
        diff = self._state.write(repository.did, [*duplicates, write])
        return models.ComAtprotoRepoCreateRecord.Response(
            uri=_get_uri(repository.did, write.collection, write.rkey),
            cid=_get_cid(diff, write),
            commit=_get_meta(diff),
            validation_status=prepared.status,
        )

    def put_record(
        self, data: models.ComAtprotoRepoPutRecord.ServerData, ctx: Context[Token]
    ) -> models.ComAtprotoRepoPutRecord.Response:
        repository = self._get_own_repository(data.repo, ctx.auth)
        current = repository.get_cid(data.collection, data.rkey)
        kind = CreateRecord if current is None else UpdateRecord
        write, status = self._prepare(kind, repository, data.collection, data.rkey, data.record, data.validate_)

        uri = _get_uri(repository.did, write.collection, write.rkey)
        if current is not None and current == repository.compute_cid(write):
            return models.ComAtprotoRepoPutRecord.Response(uri=uri, cid=str(current), validation_status=status)

        _check_head(repository, data.swap_commit)
        if 'swap_record' in data.model_fields_set:
            _check_swap(data.swap_record, current)

        diff = self._state.write(repository.did, [write])
        return models.ComAtprotoRepoPutRecord.Response(
            uri=uri, cid=_get_cid(diff, write), commit=_get_meta(diff), validation_status=status
        )

    def delete_record(
        self, data: models.ComAtprotoRepoDeleteRecord.ServerData, ctx: Context[Token]
    ) -> models.ComAtprotoRepoDeleteRecord.Response:
        repository = self._get_own_repository(data.repo, ctx.auth)
        current = repository.get_cid(data.collection, data.rkey)
        if current is None:
            return models.ComAtprotoRepoDeleteRecord.Response()

        _check_head(repository, data.swap_commit)
        if data.swap_record is not None:
            _check_swap(data.swap_record, current)

        diff = self._state.write(repository.did, [DeleteRecord(data.collection, data.rkey)])
        return models.ComAtprotoRepoDeleteRecord.Response(commit=_get_meta(diff))

    def apply_writes(self, data: _ApplyWrites.ServerData, ctx: Context[Token]) -> _ApplyWrites.Response:
        repository = self._get_own_repository(data.repo, ctx.auth)
        if len(data.writes) > _MAX_WRITES:
            raise InvalidRequestError(f'Too many writes. Max: {_MAX_WRITES}')

        prepared = [self._prepare_any(repository, write, data.validate_) for write in data.writes]
        _check_head(repository, data.swap_commit)
        diff = self._state.write(repository.did, [write for write, _ in prepared])

        return _ApplyWrites.Response(
            commit=_get_meta(diff),
            results=[self._describe_result(repository, write, status) for write, status in prepared],
        )

    def upload_blob(self, data: bytes, ctx: Context[Token]) -> models.ComAtprotoRepoUploadBlob.Response:
        account = self._get_account(ctx.auth.did)
        content_type = ctx.request.headers.get('content-type')
        if not content_type:
            raise InvalidRequestError('Request encoding (Content-Type) required but not provided')

        blob = Blob.from_upload(data, content_type)
        self._state.repositories[account.did].add_blob(blob)
        return models.ComAtprotoRepoUploadBlob.Response(blob=blob.ref)

    def _prepare(
        self,
        kind: t.Union[t.Type[CreateRecord], t.Type[UpdateRecord]],
        repository: Repository,
        collection: str,
        rkey: str,
        value: object,
        validate: t.Optional[bool],
    ) -> _PreparedWrite:
        record = read_record(value, collection)
        status = self._state.validator.validate(record, rkey, validate)
        return _PreparedWrite(kind(collection, rkey, record), status)

    def _prepare_any(
        self,
        repository: Repository,
        write: t.Union[_ApplyWrites.Create, _ApplyWrites.Update, _ApplyWrites.Delete],
        validate: t.Optional[bool],
    ) -> t.Tuple[Write, t.Optional[ValidationStatus]]:
        if isinstance(write, _ApplyWrites.Delete):
            return DeleteRecord(write.collection, write.rkey), None

        kind = CreateRecord if isinstance(write, _ApplyWrites.Create) else UpdateRecord
        rkey = write.rkey or repository.create_rkey()
        return self._prepare(kind, repository, write.collection, rkey, write.value, validate)

    def _describe_record(
        self, did: str, collection: str, record: StoredRecord
    ) -> models.ComAtprotoRepoListRecords.Record:
        uri = _get_uri(did, collection, record.rkey)
        return models.ComAtprotoRepoListRecords.Record(uri=uri, cid=str(record.cid), value=_to_json_form(record))

    def _describe_result(
        self, repository: Repository, write: Write, status: t.Optional[ValidationStatus]
    ) -> t.Union[_ApplyWrites.CreateResult, _ApplyWrites.UpdateResult, _ApplyWrites.DeleteResult]:
        if isinstance(write, DeleteRecord):
            return _ApplyWrites.DeleteResult()

        result = _ApplyWrites.CreateResult if isinstance(write, CreateRecord) else _ApplyWrites.UpdateResult
        uri = _get_uri(repository.did, write.collection, write.rkey)
        return result(uri=uri, cid=str(repository.compute_cid(write)), validation_status=status)


def _parse_cursor(cursor: str) -> t.Tuple[int, str]:
    created_at, _, did = cursor.partition('::')
    if not (created_at.isascii() and created_at.isdigit() and did) or '::' in did:
        raise InvalidRequestError('Malformed cursor')

    return int(created_at), did


class _SyncMethods(_Methods):
    def get_repo(self, params: models.ComAtprotoSyncGetRepo.ServerParams, ctx: Context[t.Optional[Token]]) -> bytes:
        return self._find_repository(params.did, ctx.auth).export(params.since)

    def get_record(self, params: models.ComAtprotoSyncGetRecord.ServerParams, ctx: Context[t.Optional[Token]]) -> bytes:
        return self._find_repository(params.did, ctx.auth).prove_record(params.collection, params.rkey)

    def get_blocks(self, params: models.ComAtprotoSyncGetBlocks.ServerParams, ctx: Context[t.Optional[Token]]) -> bytes:
        return self._find_repository(params.did, ctx.auth).export_blocks([parse_cid(cid) for cid in params.cids])

    def get_latest_commit(
        self, params: models.ComAtprotoSyncGetLatestCommit.ServerParams, ctx: Context[t.Optional[Token]]
    ) -> models.ComAtprotoSyncGetLatestCommit.Response:
        repository = self._find_repository(params.did, ctx.auth)
        return models.ComAtprotoSyncGetLatestCommit.Response(cid=str(repository.head), rev=repository.commit.rev)

    def get_repo_status(
        self, params: models.ComAtprotoSyncGetRepoStatus.ServerParams, _: Context[None]
    ) -> models.ComAtprotoSyncGetRepoStatus.Response:
        account = self._state.find_account(params.did)
        if account is None:
            raise InvalidRequestError(f'Could not find repo for DID: {params.did}', error='RepoNotFound')

        rev = self._state.repositories[account.did].commit.rev if account.status is None else None
        return models.ComAtprotoSyncGetRepoStatus.Response(
            did=account.did, active=account.status is None, status=account.status, rev=rev
        )

    def list_repos(
        self, params: models.ComAtprotoSyncListRepos.ServerParams, _: Context[None]
    ) -> models.ComAtprotoSyncListRepos.Response:
        keys = sorted((self._state.created_at[did], did) for did in self._state.accounts)
        if params.cursor:
            after = _parse_cursor(params.cursor)
            keys = [key for key in keys if key > after]

        page = keys[: params.limit]
        return models.ComAtprotoSyncListRepos.Response(
            repos=[self._describe_repo(did) for _, did in page],
            cursor=f'{page[-1][0]}::{page[-1][1]}' if page else None,
        )

    def _describe_repo(self, did: str) -> models.ComAtprotoSyncListRepos.Repo:
        repository, status = self._state.repositories[did], self._state.accounts[did].status
        return models.ComAtprotoSyncListRepos.Repo(
            did=did, head=str(repository.head), rev=repository.commit.rev, active=status is None, status=status
        )

    def get_blob(
        self, params: models.ComAtprotoSyncGetBlob.ServerParams, ctx: Context[t.Optional[Token]]
    ) -> Reply[bytes]:
        blob = self._find_repository(params.did, ctx.auth).get_blob(params.cid)
        if blob is None:
            raise InvalidRequestError('Blob not found', error='BlobNotFound')

        headers = {**_BLOB_HEADERS, 'content-disposition': f'attachment; filename="{params.cid}"'}
        return Reply(blob.data, encoding=blob.mime_type, headers=headers)

    def subscribe_repos(
        self, params: models.ComAtprotoSyncSubscribeRepos.ServerParams, ctx: Context[None]
    ) -> t.Iterator[models.ComAtprotoSyncSubscribeRepos.Message]:
        return self._state.events.subscribe(params.cursor, ctx)


def get_methods(state: PdsState, create_account: CreateAccount, limits: Limits) -> t.List[Method]:
    """Get the lexicon modules with their handlers."""
    server = _ServerMethods(state, create_account, limits)
    repo = _RepoMethods(state, create_account, limits)
    sync = _SyncMethods(state, create_account, limits)

    access = SessionAuth(state.sessions, 'access')
    owner = access.optional()
    refresh = SessionAuth(state.sessions, 'refresh')
    expired_refresh = SessionAuth(state.sessions, 'refresh', allow_expired=True)
    write_limits = replace(limits, json_body=_MAX_WRITE_BODY)

    return [
        Method(models.AppBskyActorGetProfile, server.get_profile),
        Method(models.ComAtprotoIdentityResolveHandle, server.resolve_handle),
        Method(models.ComAtprotoIdentityUpdateHandle, server.update_handle, access),
        Method(models.ComAtprotoServerActivateAccount, server.activate_account, access),
        Method(models.ComAtprotoServerCreateAccount, server.create_account),
        Method(models.ComAtprotoServerCreateSession, server.create_session),
        Method(models.ComAtprotoServerDeactivateAccount, server.deactivate_account, access),
        Method(models.ComAtprotoServerDeleteSession, server.delete_session, expired_refresh),
        Method(models.ComAtprotoServerDescribeServer, server.describe_server),
        Method(models.ComAtprotoServerGetSession, server.get_session, access),
        Method(models.ComAtprotoServerRefreshSession, server.refresh_session, refresh),
        Method(models.ComAtprotoRepoApplyWrites, repo.apply_writes, access, write_limits),
        Method(models.ComAtprotoRepoCreateRecord, repo.create_record, access, write_limits),
        Method(models.ComAtprotoRepoDeleteRecord, repo.delete_record, access),
        Method(models.ComAtprotoRepoDescribeRepo, repo.describe_repo),
        Method(models.ComAtprotoRepoGetRecord, repo.get_record),
        Method(models.ComAtprotoRepoListRecords, repo.list_records),
        Method(models.ComAtprotoRepoPutRecord, repo.put_record, access, write_limits),
        Method(models.ComAtprotoRepoUploadBlob, repo.upload_blob, access),
        Method(models.ComAtprotoSyncGetBlob, sync.get_blob, owner),
        Method(models.ComAtprotoSyncGetBlocks, sync.get_blocks, owner),
        Method(models.ComAtprotoSyncGetLatestCommit, sync.get_latest_commit, owner),
        Method(models.ComAtprotoSyncGetRecord, sync.get_record, owner),
        Method(models.ComAtprotoSyncGetRepo, sync.get_repo, owner),
        Method(models.ComAtprotoSyncGetRepoStatus, sync.get_repo_status),
        Method(models.ComAtprotoSyncListRepos, sync.list_repos),
        Method(models.ComAtprotoSyncSubscribeRepos, sync.subscribe_repos),
    ]
