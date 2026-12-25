---
description: "Where the Python OAuth client keeps sessions: memory, a file, SQLite and Redis, encryption of tokens, and how to write your own storage."
---

# Session storage

Where an OAuth client keeps the sessions of accounts and the logins that are under way. Which one to choose is explained in the [OAuth guide](../guides/oauth.md).

`RedisStorage` and `AsyncRedisStorage` need the `redis` extra: `pip install "atproto[redis]"`.

```{eval-rst}
.. automodule:: atproto_oauth.stores
   :members:
   :show-inheritance:
```
