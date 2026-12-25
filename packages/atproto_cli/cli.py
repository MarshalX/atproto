import contextlib
import functools
import logging
import os
import shutil
import typing as t
from pathlib import Path

import click
import typing_extensions as te
from atproto_codegen.clients.generate_async_client import gen_client
from atproto_codegen.config import CodegenConfig
from atproto_codegen.diagnostics import clear_warnings, get_warnings
from atproto_codegen.exceptions import CodegenError
from atproto_codegen.models import builder
from atproto_codegen.models.generator import generate_models
from atproto_codegen.namespaces.generator import generate_namespaces
from atproto_codegen.subscriptions.generator import generate_subscriptions
from atproto_codegen.utils import find_ruff
from atproto_core.exceptions import AtProtocolError
from atproto_core.nsid import NSID
from atproto_lexicon._installer import LexiconInstaller

_F = t.TypeVar('_F', bound=t.Callable[..., t.Any])


class AliasedGroup(click.Group):
    """Ref: https://click.palletsprojects.com/en/8.1.x/advanced/."""

    @te.override
    def get_command(self, ctx: click.Context, cmd_name: str) -> t.Optional[click.Command]:
        rv = click.Group.get_command(self, ctx, cmd_name)
        if rv is not None:
            return rv

        matches = [x for x in self.list_commands(ctx) if x.startswith(cmd_name)]
        if not matches:
            return None
        if len(matches) > 1:
            ctx.fail(f'Too many matches: {", ".join(sorted(matches))}')

        return click.Group.get_command(self, ctx, matches[0])

    @te.override
    def resolve_command(
        self, ctx: click.Context, args: t.List[str]
    ) -> t.Tuple[t.Optional[str], t.Optional[click.Command], t.List[str]]:
        # always return the full command name
        _, cmd, args = super().resolve_command(ctx, args)

        name = None
        if cmd:
            name = cmd.name

        return name, cmd, args


def echo(ctx: click.Context, *args: t.Any) -> None:
    if not ctx.obj.get('silent'):
        click.echo(*args)


def _reports_codegen_errors(func: _F) -> _F:
    """Turn generator errors into CLI errors: a message instead of a traceback."""

    @functools.wraps(func)
    def wrapper(*args: t.Any, **kwargs: t.Any) -> t.Any:
        try:
            return func(*args, **kwargs)
        except CodegenError as e:
            raise click.ClickException(str(e)) from e

    return t.cast('_F', wrapper)


@click.group(cls=AliasedGroup)
@click.option('--silent', '-s', is_flag=True, default=False, help='Disable output.')
@click.pass_context
def atproto_cli(ctx: click.Context, silent: bool) -> None:
    """CLI of AT Protocol SDK for Python."""
    ctx.ensure_object(dict)
    ctx.obj['silent'] = silent


@atproto_cli.group(cls=AliasedGroup)
@click.option('--lexicon-dir', type=click.Path(exists=True), default=None, help='Path to dir with .JSON lexicon files.')
@click.pass_context
@_reports_codegen_errors
def gen(ctx: click.Context, lexicon_dir: t.Optional[str]) -> None:
    ctx.obj['lexicon_dir'] = Path(lexicon_dir) if lexicon_dir else None
    builder.clear_caches()
    find_ruff()


def _build_config(ctx: click.Context, output_dir: t.Optional[str] = None) -> CodegenConfig:
    config = CodegenConfig()

    lexicon_dir = ctx.obj.get('lexicon_dir')
    if lexicon_dir:
        config = config.with_overrides(emit_lexicon_dirs=(lexicon_dir,))
    if output_dir:
        config = config.with_overrides(output_dir=Path(output_dir))

    return config


@gen.command(name='all', help='Generated models, namespaces, and async clients with default configs.')
@click.pass_context
@_reports_codegen_errors
def gen_all(ctx: click.Context) -> None:
    echo(ctx, 'Generating all:')

    config = _build_config(ctx)

    echo(ctx, '- models...')
    generate_models(config)
    echo(ctx, '- namespaces...')
    generate_namespaces(config)
    echo(ctx, '- subscriptions...')
    generate_subscriptions(config)
    echo(ctx, '- async clients...')
    _gen_async_version()

    echo(ctx, 'Done!')


def _gen_async_version() -> None:
    gen_client('client.py', 'async_client.py')


@gen.command(name='models')
@click.option(
    '--output-dir',
    type=click.Path(exists=True),
    default=None,
    help='Root of the generated package. Models are written to its "models" subdir.',
)
@click.pass_context
@_reports_codegen_errors
def gen_models(ctx: click.Context, output_dir: t.Optional[str]) -> None:
    echo(ctx, 'Generating models...')
    generate_models(_build_config(ctx, output_dir))
    echo(ctx, 'Done!')


@gen.command(name='namespaces')
@click.option('--output-dir', type=click.Path(exists=True), default=None)
@click.option('--async-filename', type=click.STRING, default=None, help='Should end with ".py".')
@click.option('--sync-filename', type=click.STRING, default=None, help='Should end with ".py".')
@click.pass_context
@_reports_codegen_errors
def gen_namespaces(
    ctx: click.Context, output_dir: t.Optional[str], async_filename: t.Optional[str], sync_filename: t.Optional[str]
) -> None:
    echo(ctx, 'Generating namespaces...')

    config = _build_config(ctx)
    generate_namespaces(
        config,
        Path(output_dir) if output_dir else None,
        async_filename,
        sync_filename,
    )

    echo(ctx, 'Done!')


_GENERATED_DIRS = ('models', 'namespaces')
_GENERATED_FILES = ('client.py', 'async_client.py', 'subscriptions.py')


def _remove_generated_code(output_dir: Path) -> None:
    """Drop what a previous run generated so modules of removed lexicons do not linger.

    The package ``__init__.py`` is kept: it is created only when missing and may be hand-edited.
    """
    for name in _GENERATED_DIRS:
        shutil.rmtree(output_dir.joinpath(name), ignore_errors=True)
    for name in _GENERATED_FILES:
        path = output_dir.joinpath(name)
        if path.is_file():
            path.unlink()


@gen.command(
    name='custom',
    help='Generate a package (models, namespaces, client) from custom lexicons. '
    'Previously generated code in the output dir is replaced.',
)
@click.option(
    '--output-dir', type=click.Path(), required=True, help='Root of the package to generate. Created if missing.'
)
@click.option('--package', type=click.STRING, required=True, help='Import name of the generated package.')
@click.option('--no-client', is_flag=True, default=False, help='Generate models and namespaces only.')
@click.option(
    '--skip-invalid',
    is_flag=True,
    default=False,
    help='Leave out what can not be generated instead of failing: unparseable lexicons, '
    'references to missing definitions (typed as unknown), and methods without a usable body.',
)
@click.pass_context
@_reports_codegen_errors
def gen_custom(ctx: click.Context, output_dir: str, package: str, no_client: bool, skip_invalid: bool) -> None:
    lexicon_dir = ctx.obj.get('lexicon_dir')
    if not lexicon_dir:
        raise click.UsageError("'--lexicon-dir' is required. Pass it before the subcommand: atp gen --lexicon-dir ...")

    config = CodegenConfig(
        emit_lexicon_dirs=(lexicon_dir,), output_dir=Path(output_dir), package=package, skip_invalid=skip_invalid
    )

    clear_warnings()
    echo(ctx, f'Generating {package}:')
    _remove_generated_code(config.output_dir)
    echo(ctx, '- models...')
    generate_models(config)
    echo(ctx, '- namespaces...')
    generate_namespaces(config, with_client=not no_client)
    echo(ctx, '- subscriptions...')
    generate_subscriptions(config)

    warnings = get_warnings()
    if warnings:
        echo(ctx, f'Warnings ({len(warnings)}):')
        for warning in warnings:
            echo(ctx, f'- {warning}')

    echo(ctx, f'Done! Package written to {config.output_dir}')


@gen.command(name='async')
@click.pass_context
@_reports_codegen_errors
def gen_async_version(ctx: click.Context) -> None:
    echo(ctx, 'Generating async clients...')
    _gen_async_version()
    echo(ctx, 'Done!')


def _reports_lexicon_errors(func: _F) -> _F:
    """Turn errors of the installer into CLI errors: a message instead of a traceback."""

    @functools.wraps(func)
    def wrapper(*args: t.Any, **kwargs: t.Any) -> t.Any:
        try:
            return func(*args, **kwargs)
        except (AtProtocolError, OSError) as e:
            raise click.ClickException(str(e)) from e

    return t.cast('_F', wrapper)


def _lexicon_paths(func: _F) -> _F:
    manifest = click.option(
        '--manifest',
        type=click.Path(dir_okay=False, path_type=Path),
        default='lexicons.json',
        show_default=True,
        help='Path to the manifest.',
    )
    lexicons = click.option(
        '--lexicons',
        type=click.Path(file_okay=False, path_type=Path),
        default='lexicons',
        show_default=True,
        help='Path to the dir with installed lexicons.',
    )
    return manifest(lexicons(func))


@atproto_cli.group(cls=AliasedGroup)
def lex() -> None:
    """Lexicons of a project, listed in lexicons.json."""


@lex.command(
    name='install',
    help='Install the lexicons of the manifest and those they refer to. NSIDS are added to the manifest first.',
)
@click.argument('nsids', nargs=-1)
@click.option('--ci', is_flag=True, default=False, help='Fail instead of changing the manifest.')
@_lexicon_paths
@click.pass_context
@_reports_lexicon_errors
def lex_install(ctx: click.Context, nsids: t.Tuple[str, ...], ci: bool, manifest: Path, lexicons: Path) -> None:
    if ci and nsids:
        raise click.UsageError("'--ci' does not add lexicons. Leave out the NSIDs.")
    if not nsids and not manifest.exists():
        raise click.UsageError(f'{manifest} does not exist. Pass the NSID of a lexicon to create it.')

    installed = LexiconInstaller(manifest, lexicons).install(nsids, locked=ci)
    echo(ctx, f'Done! {len(installed)} lexicons in {lexicons}')


@lex.command(
    name='update',
    help='Install the latest versions of installed lexicons. INCLUDE are NSID patterns such as "com.example.*". '
    'Everything is updated without them.',
)
@click.argument('include', nargs=-1)
@click.option('--exclude', multiple=True, help='NSID pattern to leave as it is. Can be repeated.')
@_lexicon_paths
@click.pass_context
@_reports_lexicon_errors
def lex_update(
    ctx: click.Context, include: t.Tuple[str, ...], exclude: t.Tuple[str, ...], manifest: Path, lexicons: Path
) -> None:
    if not manifest.exists():
        raise click.UsageError(f'{manifest} does not exist.')

    installed = LexiconInstaller(manifest, lexicons).update(include or ('*',), exclude)
    echo(ctx, f'Done! {len(installed)} lexicons in {lexicons}')


@lex.command(name='status', help='Compare installed lexicons with the manifest. Fails if they differ.')
@_lexicon_paths
@click.pass_context
@_reports_lexicon_errors
def lex_status(ctx: click.Context, manifest: Path, lexicons: Path) -> None:
    if not manifest.exists():
        raise click.UsageError(f'{manifest} does not exist.')

    statuses = LexiconInstaller(manifest, lexicons).get_status()
    differences = [status for status in statuses if status.state != 'installed']
    for status in differences:
        echo(ctx, f'{status.nsid}: {status.state}')

    echo(ctx, f'{len(statuses) - len(differences)} lexicons are installed as locked')
    if differences:
        ctx.exit(1)


@lex.command(
    name='publish',
    help='Publish new and changed lexicons to the repository of an account. INCLUDE are NSID patterns. Without them '
    'every lexicon in the dir is published whose authority names the account in DNS. '
    'The password is read from ATP_PASSWORD, or asked for.',
)
@click.argument('include', nargs=-1)
@click.option('--username', envvar='ATP_USERNAME', required=True, show_envvar=True, help='Handle or DID.')
@click.option('--yes', '-y', is_flag=True, default=False, help='Do not ask for confirmation.')
@click.option(
    '--lexicons',
    type=click.Path(exists=True, file_okay=False, path_type=Path),
    default='lexicons',
    show_default=True,
    help='Path to the dir with lexicons.',
)
@click.pass_context
@_reports_lexicon_errors
def lex_publish(ctx: click.Context, include: t.Tuple[str, ...], username: str, yes: bool, lexicons: Path) -> None:
    from atproto_cli._publisher import LexiconPublisher, read_lexicons, select_lexicons

    available = read_lexicons(lexicons)
    selected = select_lexicons(available, include) if include else available

    with contextlib.closing(LexiconPublisher(username)) as publisher:
        foreign = publisher.find_foreign_authorities(selected)
        if include and foreign:
            raise click.ClickException(f'DNS does not name {publisher.did} for {", ".join(foreign)}')
        for authority in foreign:
            echo(ctx, f'Skipping {authority}: _lexicon.{authority} does not name {publisher.did}')

        own = {nsid: lexicon for nsid, lexicon in selected.items() if NSID.from_str(nsid).authority not in foreign}
        changes = publisher.find_changes(own, available)
        if not changes:
            echo(ctx, 'Nothing to publish')
            return

        for change in changes:
            echo(ctx, change.describe())
        if not yes:
            click.confirm(f'Publish {len(changes)} lexicons to {publisher.did}?', abort=True)

        password = os.environ.get('ATP_PASSWORD') or click.prompt('Password', hide_input=True)
        for change in publisher.publish(password, changes):
            echo(ctx, f'Published {change.nsid}')


@atproto_cli.group(cls=AliasedGroup)
def indexer() -> None:
    """Indexers of the network."""


@indexer.command(
    name='run',
    help='Run the indexer at TARGET, such as module:indexer, until SIGINT or SIGTERM. Run one for each deployment.',
)
@click.argument('target')
@click.option(
    '--log-level',
    type=click.Choice(['debug', 'info', 'warning', 'error']),
    default='info',
    show_default=True,
    help='Level of the log on stderr. Ignored if the module sets up logging.',
)
@click.pass_context
def indexer_run(ctx: click.Context, target: str, log_level: str) -> None:
    from atproto_cli._indexer import load_indexer, run_indexer

    loaded = load_indexer(target)
    logging.basicConfig(level=log_level.upper(), format='%(asctime)s %(levelname)s %(name)s: %(message)s')
    echo(ctx, f'Running {target}. Press Ctrl+C to stop.')
    try:
        run_indexer(loaded)
    except AtProtocolError as e:
        logging.getLogger('atproto_cli').error('The indexer failed', exc_info=e)
        raise click.ClickException(str(e)) from e

    echo(ctx, f'Stopped: {loaded.stats}')


@atproto_cli.group(cls=AliasedGroup)
def new() -> None:
    """Create a small working project.

    A feed generator has a template of its own: https://github.com/MarshalX/bluesky-feed-generator
    """


def _create_project(ctx: click.Context, name: str, directory: Path) -> None:
    from atproto_cli._templates import copy_template

    try:
        files = copy_template(name, directory)
    except OSError as e:
        raise click.ClickException(str(e)) from e

    for file in files:
        echo(ctx, f'- {directory / file}')


@new.command(name='service', help='XRPC service with lexicons of its own in DIRECTORY, which must be new or empty.')
@click.argument('directory', type=click.Path())
@click.pass_context
@_reports_codegen_errors
def new_service(ctx: click.Context, directory: str) -> None:
    find_ruff()
    root = Path(directory)
    _create_project(ctx, 'service', root)
    ctx.obj['lexicon_dir'] = root / 'lexicons'
    ctx.invoke(gen_custom, output_dir=str(root / 'lexicon'), package='lexicon', no_client=True, skip_invalid=False)
    echo(ctx, f'Next: {root / "README.md"}')


@new.command(name='labeler', help='Labeler in DIRECTORY, which must be new or empty.')
@click.argument('directory', type=click.Path())
@click.pass_context
def new_labeler(ctx: click.Context, directory: str) -> None:
    root = Path(directory)
    _create_project(ctx, 'labeler', root)
    echo(ctx, f'Next: {root / "README.md"}')


if __name__ == '__main__':
    atproto_cli()
