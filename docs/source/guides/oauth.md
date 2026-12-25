---
description: "AT Protocol OAuth in Python: log users in to Bluesky from a command line tool or a web service, choose scopes, store sessions, refresh tokens and log out."
seo_title: "Bluesky OAuth in Python: login for apps and websites"
---

# OAuth

OAuth lets a user authorize your application without giving it a password. The user signs in on their own server, approves a list of permissions, and your application receives tokens that are bound to a key only it holds. App passwords are the older mechanism, described in [Authentication](authentication.md).

The rules are the protocol's, not this SDK's. See [atproto.com/specs/oauth](https://atproto.com/specs/oauth) and, for scopes, [atproto.com/specs/permission](https://atproto.com/specs/permission).

## The shape of it

Two objects do the work:

- An [OAuthClient](#atproto_oauth.OAuthClient) represents your application. It starts authorizations, completes them, and stores the resulting sessions.
- An [OAuthSession](#atproto_oauth.OAuthSession) represents one account that authorized your application. You pass it to [login_oauth](#atproto_client.client.client.Client.login_oauth), and from then on the client behaves as usual.

Every flow has the same three steps. You send the user to the URL `authorize` returns, they come back to your redirect URI with query parameters, and `callback` turns those into a session:

```python
url = oauth_client.authorize('alice.bsky.social')
result = oauth_client.callback(query_params)
client.login_oauth(result.session)
```

The session signs every request and refreshes its tokens on its own. Nothing else about [Client](#atproto_client.client.client.Client) changes: namespaces, `send_post`, `clone()` and proxies all work.

## Pick a kind of client

There is no registration. A client is identified by a URL that serves its metadata, and the three constructors differ in where that metadata comes from.

| Constructor | For | Needs |
|---|---|---|
| [loopback](#atproto_oauth.OAuthClient.loopback) | command line tools, development | nothing |
| [public](#atproto_oauth.OAuthClient.public) | applications that cannot keep a secret | the metadata hosted at an HTTPS URL |
| [confidential](#atproto_oauth.OAuthClient.confidential) | web services | hosted metadata and a signing key |

Authorization servers give confidential clients longer sessions, because a compromised key can be withdrawn.

### A command line tool

A loopback client uses `http://localhost` as its client ID and receives the redirect on a port of the local machine. [login_with_browser](#atproto_oauth.OAuthClient.login_with_browser) does the three steps for you: it listens on a free port, opens the browser, waits for the user and returns the session.

```python
from atproto import Client, OAuthClient, models

oauth_client = OAuthClient.loopback(scope=f'atproto repo:{models.ids.AppBskyFeedPost}?action=create')
session = oauth_client.login_with_browser('alice.bsky.social')

client = Client()
client.login_oauth(session)
```

The full example also keeps the session in a file, so the browser is needed only once:

```{literalinclude} ../../../examples/oauth/loopback_cli.py
:language: python
:caption: examples/oauth/loopback_cli.py
```

The browser ends on a short page that says whether the authorization went through. Pass `page` to show your own. It receives the query parameters of the redirect and returns HTML:

```python
def page(params):
    if 'error' in params:
        return '<h1>Login was cancelled</h1>'

    return '<h1>Logged in. You can close this tab.</h1>'


session = oauth_client.login_with_browser('alice.bsky.social', page=page)
```

The parameters come from the network. Escape any of them you put into the page, for example with `html.escape`.

If you need more control, such as your own waiting loop or user interface, run the steps yourself with [LoopbackCallbackServer](#atproto_oauth.LoopbackCallbackServer). This is what `login_with_browser` does:

```python
from atproto import LoopbackCallbackServer

with LoopbackCallbackServer(oauth_client.client_metadata['redirect_uris']) as server:
    url = oauth_client.authorize('alice.bsky.social', redirect_uri=server.redirect_uri)
    print(url)

    session = oauth_client.callback(server.wait(timeout=300)).session
```

### A web service

[OAuthWebFlow](#atproto_server.auth.oauth.OAuthWebFlow) adds a login to a website: it serves the metadata and the public keys of your client, starts the authorization, handles the callback, and keeps the user logged in with a signed cookie. Every framework that the SDK has an adapter for uses the same class. With Flask:

```python
import json
import os

from atproto import Client, OAuthClient, OAuthSession, models
from atproto_oauth.stores import RedisStorage
from atproto_server.auth.oauth import OAuthWebFlow, SignedCookie
from atproto_server.ext.flask import mount_oauth, require_auth
from flask import Flask, redirect, request

app = Flask(__name__)
storage = RedisStorage(os.environ['REDIS_URL'])

oauth_client = OAuthClient.confidential(
    client_id='https://app.example.com/oauth/client-metadata.json',
    redirect_uri='https://app.example.com/oauth/callback',
    scope=f'atproto repo:{models.ids.AppBskyFeedPost}?action=create',
    keys=[json.loads(os.environ['OAUTH_PRIVATE_JWK'])],
    metadata={'client_name': 'Example', 'jwks_uri': 'https://app.example.com/oauth/jwks.json'},
    state_store=storage.states,
    session_store=storage.sessions,
    lock=storage.lock,
)
login = OAuthWebFlow(oauth_client, SignedCookie(os.environ['COOKIE_SECRET']), after_login='/home')
mount_oauth(app, login)


@app.get('/')
def index():
    return """
        <form method="post" action="/oauth/login">
            <input name="identifier" placeholder="alice.bsky.social">
            <button>Log in</button>
        </form>
    """


@app.get('/home')
@require_auth(login.user)
def home(user: OAuthSession):
    return f"""
        <p>{user.did}</p>
        <form method="post" action="/post"><input name="text"><button>Post</button></form>
        <form method="post" action="/oauth/logout"><button>Log out</button></form>
    """


@app.post('/post')
@require_auth(login.user)
def post(user: OAuthSession):
    client = Client()
    client.login_oauth(user)
    client.send_post(request.form['text'])
    return redirect('/home')
```

The paths of the callback, the metadata and the keys come from the URLs of the client. `POST /oauth/login` takes `identifier`, which is a handle or a DID, and optionally `next`, the path to go to after this login. A script can send the same fields as JSON and gets `{"url": "..."}` to navigate to.

`login.user` authenticates a request like any other [Auth](#atproto_server.auth.base.Auth), and what it gives is the [OAuthSession](#atproto_oauth.OAuthSession) of the user. A request without a login is answered with 401. Use `login.user.optional()` for pages that everyone may see; the handler then gets `None` for a visitor.

Generate the cookie secret with `python -c "import secrets; print(secrets.token_urlsafe(32))"`. To replace it without logging anyone out, pass `SignedCookie([new_secret, old_secret])` until the cookies signed with the old one have expired, which takes 14 days unless you set `max_age`.

What the login takes care of:

- A callback only completes in the browser that started the login. Otherwise an attacker could sign someone else's browser in to the attacker's account.
- Login and logout accept only `POST` requests from your own pages. Routes behind `login.user` refuse requests from other sites too, unless they are `GET`, `HEAD` or `OPTIONS`. List other origins that you trust in `trusted_origins`. `GET` routes must not change anything.
- `after_login`, `after_logout` and `next` can only be paths of your application.
- The cookie holds no tokens and cannot be read by scripts. It is useless once the session is deleted from the store.
- Errors of the authorization server are escaped. A `render_error` function of your own must do the same with [LoginFailure](#atproto_server.auth.oauth.LoginFailure).

What is left to you:

- Send `Cache-Control: private` or `no-store` with every page that depends on the user, so that no shared cache keeps it.
- Limit how often one visitor can call `POST /oauth/login`, in your proxy or framework. Every call makes your server send requests to hosts that the visitor chose, and stores a login attempt.
- Applications on one host share its cookies, whatever port or path they use. Give each its own: `SignedCookie(secret, name='example-session')`.
- `trusted_origins` works only for origins of the same site, such as `https://admin.example.com` for `https://app.example.com`. Browsers do not send the cookie with requests from other sites.

Logging out revokes the session of the account, so it logs the account out in all browsers.

For development, use a loopback client and open the application at `http://127.0.0.1:5000`, not at `localhost`: a browser treats them as different sites.

```python
oauth_client = OAuthClient.loopback('http://127.0.0.1/oauth/callback')
login = OAuthWebFlow(oauth_client, SignedCookie(os.environ['COOKIE_SECRET']))
```

Generate the key once with [generate_p256_jwk](#atproto_crypto.jwk.generate_p256_jwk) and keep it secret:

```python
import json

from atproto_crypto.jwk import generate_p256_jwk

print(json.dumps(generate_p256_jwk(kid='key-1')))
```

To rotate, put the new key first in `keys` and keep the old one after it. New sessions use the first key; a session keeps the key it started with, which the specification requires. Remove the old key once the sessions that used it are gone.

### Async

In an asynchronous framework, use [AsyncOAuthWebFlow](#atproto_server.auth.oauth.AsyncOAuthWebFlow) with [AsyncOAuthClient](#atproto_oauth.AsyncOAuthClient). With FastAPI:

```python
import os

from atproto import AsyncOAuthClient, AsyncOAuthSession
from atproto_server.auth.oauth import AsyncOAuthWebFlow, SignedCookie
from atproto_server.ext.fastapi import depends, mount_oauth
from fastapi import FastAPI

app = FastAPI()
oauth_client = AsyncOAuthClient.loopback('http://127.0.0.1/oauth/callback')
login = AsyncOAuthWebFlow(oauth_client, SignedCookie(os.environ['COOKIE_SECRET']), after_login='/me')
mount_oauth(app, login)


@app.get('/me')
async def me(user: AsyncOAuthSession = depends(login.user)):
    return {'did': user.did}
```

[AsyncOAuthClient](#atproto_oauth.AsyncOAuthClient) has the same methods as coroutines and produces an [AsyncOAuthSession](#atproto_oauth.AsyncOAuthSession) for [AsyncClient](#atproto_client.client.async_client.AsyncClient). Its stores and callbacks may be synchronous or asynchronous.

```python
from atproto import AsyncClient, AsyncOAuthClient

oauth_client = AsyncOAuthClient.loopback()
session = await oauth_client.restore('did:plc:kvwvcn5iqfooopmyzvb4qzba')

client = AsyncClient()
await client.login_oauth(session)
```

A session works only with the client of its kind. Using an `OAuthSession` with `AsyncClient` raises an error on the first request.

## Scopes

A scope is the list of permissions your application asks for. `atproto` is mandatory. The rest should be as narrow as the application allows:

```python
scope = f'atproto repo:{models.ids.AppBskyFeedPost}?action=create blob:image/*'
```

A lexicon can bundle permissions into a permission set, which is requested by its NSID. Those of the bundled lexicons are in `models.ids`:

```python
from atproto import models
from atproto_oauth.scopes import IncludeScope

full_app = IncludeScope(models.ids.AppBskyAuthFullApp, aud='did:web:api.bsky.app#bsky_appview')
scope = f'atproto {full_app}'
```

Access to [Spaces](spaces.md) is granted by `space:` permissions, by space type and authority. The [Spaces guide](spaces.md#scopes) lists what each form grants:

```python
from atproto_oauth.scopes import SpacePermission

forums = SpacePermission('com.example.forum', authority='*', action=('read',))
scope = f'atproto {forums}'  # atproto space:com.example.forum?authority=*&action=read
```

`transition:generic` grants roughly what an app password does, and no access to spaces. The protocol marks it as transitional; prefer granular permissions in new applications.

The user may approve less than you asked for. Check what was granted instead of assuming:

```python
if session.permissions.allows_repo(collection=models.ids.AppBskyFeedPost, action='create'):
    ...
```

[permissions](#atproto_oauth.OAuthSession.permissions) understands both granular permissions and the transitional scopes. A space is checked by its type, authority and key:

```python
if session.permissions.allows_space('com.example.forum', 'did:plc:abc', 'general', action='read'):
    ...
```

[login_oauth](#atproto_client.client.client.Client.login_oauth) does not fetch the profile of the account, because a narrow scope does not cover `app.bsky.actor.getProfile`. Pass `fetch_bsky_profile=True` if yours does. Without a profile, `client.me` is `None`; methods such as `send_post` use the DID of the session.

## Storing sessions

A session holds tokens and a private key, and it changes every time the tokens are refreshed. The OAuth client writes it to a store, keyed by DID, on every change. By default that store is in memory, so sessions are lost when the process exits.

The SDK comes with stores for the common cases:

| Storage | For |
|---|---|
| [MemoryStore](#atproto_oauth.stores.MemoryStore) | tests, and scripts that log in every time |
| [JsonFileStore](#atproto_oauth.stores.JsonFileStore) | a script used by one person |
| [SQLiteStorage](#atproto_oauth.stores.SQLiteStorage) | a service on one machine, with any number of processes |
| [RedisStorage](#atproto_oauth.stores.RedisStorage) | a service on several machines |

The last two hold everything that processes must share. Pass all three parts to the client:

```python
from atproto_oauth.stores import RedisStorage

storage = RedisStorage('redis://localhost:6379/0')
oauth_client = OAuthClient.loopback(
    state_store=storage.states,
    session_store=storage.sessions,
    lock=storage.lock,
)
```

`sessions` holds sessions, `states` holds authorization requests between `authorize` and `callback`, and `lock` is explained in [Token refresh](#token-refresh). Redis needs `pip install "atproto[redis]"`. [AsyncSQLiteStorage](#atproto_oauth.stores.AsyncSQLiteStorage) and [AsyncRedisStorage](#atproto_oauth.stores.AsyncRedisStorage) are for `AsyncOAuthClient`. Pass `cipher`, for example a `cryptography.fernet.Fernet`, to encrypt what is stored.

A session that cannot be read, because the key was lost or because it was stored before you added `cipher`, counts as no session: the user has to log in again, and the new login replaces it. To change the key without logging anyone out, pass `MultiFernet([new, old])`. To start encrypting an existing store, accept the old values for a while. Every session is encrypted when its tokens are refreshed:

```python
import os

from atproto_oauth.stores import SQLiteStorage
from cryptography.fernet import Fernet


class MigratingCipher:
    def __init__(self, key: str) -> None:
        self._fernet = Fernet(key)

    def encrypt(self, data: bytes) -> bytes:
        return self._fernet.encrypt(data)

    def decrypt(self, token: bytes) -> bytes:
        # an unencrypted value is a JSON object, which no Fernet token looks like
        return token if token.startswith(b'{') else self._fernet.decrypt(token)


storage = SQLiteStorage('oauth.sqlite3', cipher=MigratingCipher(os.environ['STORAGE_KEY']))
```

Switch to plain `Fernet` later. Users who have not been active since then log in again.

Redis must not evict these keys, and it must persist them if logins should survive a restart. A failover to a replica can lose the latest refresh, and that user has to log in again.

To use another database, write an object with `get`, `set` and `delete` that stores [OAuthSessionData](#atproto_oauth.OAuthSessionData) by key, and another one for [OAuthStateData](#atproto_oauth.OAuthStateData). Both convert with `to_dict` and `from_dict`.

:::{warning}
Treat a stored session like a password. Anyone who reads it can act as the account until the session is revoked.
:::

To get a session back later, ask the OAuth client for it by DID:

```python
session = oauth_client.restore('did:plc:kvwvcn5iqfooopmyzvb4qzba')
```

A handle works too and is resolved to a DID first, which suits a script. A web service should restore by the DID it stored at login, because a handle can move to another account.

`on_session_updated` and `on_session_deleted` tell you when a session changed or went away, for example because the user revoked it from their account settings. They run while the OAuth client holds the lock of that account, so they must not call the OAuth client for the same account. An exception raised by one propagates to the caller.

## Token refresh

You do not refresh tokens yourself. The session refreshes them shortly before they expire, and again if the server rejects one, then repeats the request.

Refresh tokens are single-use, so two refreshes at the same time would destroy the session. Within one OAuth client this cannot happen. If several processes share a session store, they also need a common `lock`: a function that takes a DID and returns a context manager which only one process can enter at a time. `SQLiteStorage` and `RedisStorage` have one, as shown above. Their lock is renewed while it is held and passes to another process when its owner crashes.

With `AsyncOAuthClient`, a refresh that has started also ends when the request that caused it is cancelled, for example because the visitor disconnected. Call `await oauth_client.close()` when your application shuts down: it waits for such refreshes, and one that is interrupted can cost the session.

When a session can no longer be refreshed, it is deleted from the store and `on_session_deleted` is called. From then on [restore](#atproto_oauth.OAuthClient.restore) and requests through a client that still holds the session raise [TokenRefreshError](#atproto_oauth.exceptions.TokenRefreshError). The request during which the PDS rejected the tokens fails with [UnauthorizedError](#atproto_client.exceptions.UnauthorizedError). Either way, send the user through `authorize` again.

## Logging out

```python
session.revoke()
```

This revokes the tokens on the server and deletes the session from the store. [logout_oauth](#atproto_client.client.client.Client.logout_oauth) only detaches the session from a client.

## What differs from password login

- [on_session_change](#atproto_client.client.methods_mixin.session.SessionDispatchMixin.on_session_change) is not called. Use the callbacks of the OAuth client.
- [export_session_string](#atproto_client.client.methods_mixin.session.SessionMethodsMixin.export_session_string) raises. The session lives in the session store.
- Requests go to the PDS of the account, and follow it if the account moves.

## Security notes

The handle, the PDS and the authorization server of an account are all chosen by whoever is logging in, so a service that logs users in requests URLs it does not control. The OAuth client accepts a handle, a `did:plc`, a `did:web` that names a host, or the `https://` URL of a PDS, and nothing else. It refuses anything but HTTPS URLs of public hosts and does not follow redirects.

A PDS can also redirect a request, or point its name at another address after the login. A client with an OAuth session therefore makes the same checks for every request and every redirect, including those of its clones and those sent through `client.request`. It raises `NetworkError` for a refused one. The access token and the DPoP proof never follow a redirect to another origin.

:::{warning}
A client is not checked if its [Request](http-and-transport.md) has a `transport`, `mounts` or `proxy` of your own. This includes `httpx.HTTPTransport(retries=3)`. In a service that logs users in, such a transport has to refuse private addresses itself. Other options, such as `timeout`, `verify` and `limits`, keep the checks.
:::

A public name that resolves to a private address is refused as well. If the environment sets an HTTP proxy, the proxy resolves the names, so it must refuse private addresses itself.

If your accounts or servers are in a private network, or a VPN or your own DNS answers with private addresses, pass `allow_private_network=True`. It also accepts handles, `did:web` hosts, PDSs and authorization servers of a private network, over HTTPS. Clients with a session of this OAuth client follow the same setting. Anyone who can log in can then make your service send requests into that network. If you pass your own `id_resolver`, set the same option on it.

A PDS can also answer with more data than your service has memory for. A client with an OAuth session therefore refuses a response larger than 16 MiB after decompression and raises `ResponseTooLargeError`. This applies to methods whose lexicon declares JSON output or no output.

Methods that declare another output, such as `com.atproto.sync.getRepo` and `com.atproto.sync.getBlob`, are not limited, because the size of a file is not known in advance. The same goes for `invoke_query` without `output_encoding` and for requests sent through `client.request`. If your service downloads files of its users, pass the largest size it can hold in memory. That number then applies to every response:

```python
client.login_oauth(session, max_response_size=100 * 1024 * 1024)
```

`max_response_size=None` removes the limit.

In a web application, bind every login to the browser that started it. `OAuthWebFlow` does. If you write the routes yourself, pass a random `state` to `authorize`, keep it in the browser's session, and compare it with `result.state` after the callback.

`allow_http=True` relaxes these checks for a local development environment, also for clients with a session of this OAuth client. Do not use it in production.
