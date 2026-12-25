---
description: "The atp command of the Python AT Protocol SDK: generate models and clients from lexicons, install lexicons from the network, start new services and run indexers."
seo_title: "atp: command line tool of the Python atproto SDK"
---

# The atp CLI

Installing the SDK also installs a command-line tool that runs the code generator and [installs lexicons](#atp-lex) for it. The generator is the one the SDK uses on itself: the models, namespaces, and clients under `atproto_client/` are all produced by it from the JSON lexicons in `lexicons/`.

You need it for one of these reasons:

- You have **lexicons of your own** that are not baked into the SDK, and you want typed models and a working client for them. See [Custom lexicons](custom-lexicons.md).
- You use **lexicons that others publish**, and want to install them and keep their versions. See [atp lex](#atp-lex).
- You are **working on the SDK itself** and need to regenerate after a lexicon update.

## Invoking it

Three spellings, all the same program:

```bash
atp --help
atproto --help
python -m atproto_cli --help
```

Commands accept unambiguous prefixes, so these are equivalent:

```bash
atp gen --lexicon-dir ./lexicons custom --output-dir ./my_pkg --package my_pkg
atp g   --lexicon-dir ./lexicons c      --output-dir ./my_pkg --package my_pkg
```

An ambiguous prefix fails rather than guessing: `atp gen a` matches both `all` and `async` and reports `Too many matches: all, async`.

`--silent` / `-s` on the root command suppresses progress output:

```bash
atp -s gen all
```

## Ruff is required

The generator formats everything it writes by shelling out to [Ruff](https://docs.astral.sh/ruff/), using a config it owns so the output does not pick up the style of whatever project the output directory happens to sit in.

Ruff is deliberately **not** a dependency of the SDK, and is only needed when generating. If it is missing you get a `RuffNotFoundError` telling you to install it:

```bash
pip install ruff
```

The generator looks in your interpreter's script directory first, then on `PATH`.

## atp new

Creates a small working project in a new or empty directory:

```bash
atp new service my-service
atp new labeler my-labeler
```

`service`
: An XRPC server with two methods from lexicons of its own, and models generated from them. Needs [Ruff](#ruff-is-required).

`labeler`
: A [labeler](../guides/labelers.md) that stores labels and reports in SQLite, with a command that adds a label.

Both have tests and a `README.md` with the next steps. For a feed, copy [bluesky-feed-generator](https://github.com/MarshalX/bluesky-feed-generator) instead.

## atp indexer run

Runs an [indexer](../guides/indexer.md) as a process of its own:

```bash
atp indexer run posts:indexer
```

The argument is the module and the name of an `Indexer` or `AsyncIndexer` in it. The module is imported from the current directory or from an installed package.

SIGINT (Ctrl+C) or SIGTERM lets functions that are running finish and saves the position. A second signal ends the process at once. If the indexer fails, the error is logged and the exit code is 1.

`--log-level`
: `debug`, `info`, `warning` or `error` for the log on stderr. The default is `info`. Ignored if the module sets up logging itself.

## atp gen

All generation lives under `gen`. One option belongs to the **group**, not to the subcommands:

`--lexicon-dir PATH`
: Directory of `.json` lexicon files to generate code for. Defaults to the SDK's own `lexicons/`.

:::{important}
`--lexicon-dir` must come **before** the subcommand, because it belongs to `gen` rather than to what follows it:

```bash
atp gen --lexicon-dir ./lexicons custom --output-dir ./my_pkg --package my_pkg
#       ^^^^^^^^^^^^^^^^^^^^^^^^ here    ^^^^^^ not after here
```

`atp gen custom --lexicon-dir ./lexicons ...` fails with `Error: '--lexicon-dir' is required. Pass it before the subcommand`.
:::

### atp gen custom

Generate a standalone, importable package from your own lexicons. This is the one you want if you are not working on the SDK itself. It has [its own page](custom-lexicons.md).

```bash
atp gen --lexicon-dir ./lexicons custom --output-dir ./my_pkg --package my_pkg
```

| Option                | Required | Meaning                                                                                                                    |
| --------------------- | -------- | -------------------------------------------------------------------------------------------------------------------------- |
| `--output-dir PATH`   | yes      | Root of the package to generate. Created if it does not exist.                                                             |
| `--package NAME`      | yes      | Import name of the generated package. Must match the last path segment of `--output-dir` for the package to be importable. |
| `--no-client`         | no       | Emit models and namespaces only, no `client.py` / `async_client.py`.                                                       |
| `--skip-invalid`      | no       | Leave out what can not be generated instead of failing. See [Lexicons that are not valid](custom-lexicons.md#lexicons-that-are-not-valid). |

### atp gen all

Regenerate everything with the SDK's defaults: models, then namespaces, then subscriptions, then the async client. This is the SDK's own build step.

```bash
atp gen all
```

### atp gen models

```bash
atp gen models [--output-dir PATH]
```

`--output-dir` is the **package root**, not the models directory: models are written to its `models/` subdirectory.

### atp gen namespaces

```bash
atp gen namespaces [--output-dir PATH] [--sync-filename sync_ns.py] [--async-filename async_ns.py]
```

`--sync-filename` and `--async-filename` override the generated filenames and must end in `.py`.

### atp gen async

```bash
atp gen async
```

Regenerates `async_client.py` from `client.py` by rewriting the source of a hardcoded list of methods.

:::{warning}
This one is maintainer-only. It operates on the SDK's own `atproto_client/client/` files and ignores `--output-dir` and `--lexicon-dir` entirely. It will not do anything useful to a package you generated, since `atp gen custom` already emits both the sync and async sides.
:::

## atp lex

Downloads lexicons that others publish, records their versions in `lexicons.json`, and publishes lexicons of your own. Commit that file. The lexicons themselves go to `lexicons/`, ready for `atp gen --lexicon-dir ./lexicons custom`.

The manifest has the format of the `lex` tool of the TypeScript SDK, so both tools can work on one project.

| Option            | Default         | Meaning                                |
| ----------------- | --------------- | -------------------------------------- |
| `--manifest PATH` | `lexicons.json` | The manifest.                          |
| `--lexicons PATH` | `lexicons`      | Directory with the installed lexicons. |

### atp lex install

```bash
atp lex install app.bsky.feed.post   # add a lexicon, or get its latest version
atp lex install                      # install everything in the manifest
atp lex install --ci                 # the same, but fail if the manifest has to change
```

Everything that a lexicon refers to is installed with it. If one lexicon can not be obtained, nothing changes on disk.

A lexicon that is installed in its locked version is not downloaded again. If its file is missing or has other content, the lexicon is downloaded, and the latest version is what you get. Without `--ci` that version is then locked.

Files in the directory that the manifest does not list are never changed or removed.

### atp lex update

```bash
atp lex update                                         # everything
atp lex update 'com.example.*' --exclude '*.internal.*'  # only some lexicons
```

Installs the latest versions of the lexicons that match, and locks them. This includes lexicons that others refer to. The rest stays in its locked version. `--exclude` can be repeated.

### atp lex status

```bash
atp lex status
```

Compares the directory with the manifest without using the network. It lists lexicons that are `missing`, `changed`, `not locked` or `not in the manifest`, and exits with code 1 if there are any.

### atp lex publish

```bash
export ATP_USERNAME=alice.example.com
atp lex publish                  # every lexicon of yours in ./lexicons
atp lex publish 'com.example.*'  # only some lexicons
```

Writes lexicons from `--lexicons` to the repository of an account, where `atp lex install` and others find them. The manifest is not used.

The DNS of the authority must name the account. For `com.example.note` that is a TXT record at `_lexicon.example.com` with `did=` and the DID of the account. Lexicons of other authorities are skipped, or refused if you ask for them by a pattern.

The command checks the lexicons, shows which it creates and how it changes the others, and asks before it writes. `--yes` skips the question. Unchanged lexicons are not written again. If somebody else publishes a new version in the meantime, the command fails and does not overwrite it.

The password is read from `ATP_PASSWORD`, or asked for. Use an [app password](https://bsky.app/settings/app-passwords): a login that needs a code from an email is not supported.

### Where lexicons come from

By default a lexicon comes from the repository that its authority names in DNS, and its signature is verified. `resolvers` in the manifest are asked first, in their order:

```json
{
  "version": 2,
  "resolvers": [
    { "type": "directory", "path": "../shared-lexicons", "include": ["com.example.*"] },
    { "type": "repo", "repo": "alice.example.com", "include": ["org.example.*"], "exclude": ["*.internal.*"] },
    { "type": "http", "base": "https://lexicons.example.com/main/" }
  ],
  "lexicons": ["com.example.note"],
  "resolutions": {}
}
```

- `directory` and `http` expect `com/example/note.json` for `com.example.note`. Files of a directory are linked and not copied.
- `base` of `http` must be an HTTPS URL with a public host.
- `*` in `include` and `exclude` stands for one or more characters.
- A resolver with `include` and without `exclude` must have every lexicon that it includes. Any other resolver may lack one, and then the next is asked.

## Generating without the CLI

Every subcommand is a thin wrapper over a function you can call yourself. The unit of configuration is [CodegenConfig](#atproto_codegen.config.CodegenConfig), which is frozen and hashable so that two runs with different lexicons can happen in one process:

```python
from pathlib import Path

from atproto_codegen.config import CodegenConfig
from atproto_codegen.models.generator import generate_models
from atproto_codegen.namespaces.generator import generate_namespaces
from atproto_codegen.subscriptions.generator import generate_subscriptions

config = CodegenConfig(
    emit_lexicon_dirs=(Path('./lexicons'),),
    output_dir=Path('./my_pkg'),
    package='my_pkg',
)

generate_models(config)
generate_namespaces(config)
generate_subscriptions(config)
```

Useful when generation is a step in a build script rather than something you type. See the [code generator reference](reference.md) for the full API.

```{toctree}
:hidden:
:maxdepth: 1

custom-lexicons
reference
```
