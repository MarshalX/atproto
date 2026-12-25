# Servers and indexers

Programs that run all the time. For the prose, see [Building a server](../guides/server.md), [Building a labeler](../guides/labelers.md) and [Building an indexer](../guides/indexer.md). Servers inside of web frameworks are in [Using a web framework](../guides/server-frameworks.md), one example for each.

## Labeler

Labels every post that a moderator reports. The key of the labels is created on the first run.

```{literalinclude} ../../../examples/labeler/labeler.py
:language: python
:caption: examples/labeler/labeler.py
```

## Indexer

Keeps a copy of the posts of some accounts in SQLite, without those that were deleted. It continues where it stopped.

```{literalinclude} ../../../examples/indexer/indexer.py
:language: python
:caption: examples/indexer/indexer.py
```
