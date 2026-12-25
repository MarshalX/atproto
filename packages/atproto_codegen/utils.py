import keyword
import re
import shutil
import subprocess
import sys
import sysconfig
import typing as t
import unicodedata
from functools import cache
from pathlib import Path

from atproto_core.exceptions import InvalidNsidError
from atproto_core.nsid import NSID
from atproto_lexicon.models import (
    LexArray,
    LexBlob,
    LexBoolean,
    LexBytes,
    LexCidLink,
    LexDefinition,
    LexDefinitionType,
    LexInteger,
    LexObject,
    LexRecord,
    LexString,
    LexToken,
)

from atproto_codegen.config import CodegenConfig, get_config
from atproto_codegen.consts import (
    ERROR_NAME_TYPE,
    INPUT_DICT,
    INPUT_MODEL,
    MESSAGE_TYPE,
    METHOD_DESCRIPTOR,
    OUTPUT_MODEL,
    PARAMS_DICT,
    PARAMS_MODEL,
    SERVER_INPUT_MODEL,
    SERVER_PARAMS_MODEL,
)
from atproto_codegen.diagnostics import warn
from atproto_codegen.exceptions import RuffNotFoundError, UnresolvedReferenceError
from atproto_codegen.models import builder

RUFF_CONFIG_PATH = Path(__file__).parent.joinpath('ruff_generated.toml')

_VT = t.TypeVar('_VT')


@cache
def find_ruff() -> str:
    """Return the path to the Ruff binary.

    Looks in the running interpreter's script directories before falling back to ``PATH``, so a
    Ruff installed into the active virtual environment wins over an unrelated global one.

    Raises:
        RuffNotFoundError: Ruff is not installed.
    """
    executable = f'ruff{sysconfig.get_config_var("EXE")}'
    script_dirs = [
        sysconfig.get_path('scripts'),
        sysconfig.get_path('scripts', vars={'base': sys.base_prefix}),
    ]

    for script_dir in script_dirs:
        if not script_dir:
            continue

        candidate = Path(script_dir, executable)
        if candidate.is_file():
            return str(candidate)

    found = shutil.which(executable)
    if found is None:
        raise RuffNotFoundError(
            'Ruff is required to format generated code but was not found. Install it with `pip install ruff`.'
        )

    return found


def format_code(path: Path, quiet: bool = True, root: t.Optional[Path] = None) -> None:
    """Format generated code under the generator's own Ruff settings.

    Ruff resolves the per-file-ignores of ``RUFF_CONFIG_PATH`` against the working directory,
    so it runs from the generated package root rather than from wherever codegen was invoked.

    Args:
        path: File or directory to format.
        quiet: Suppress Ruff's own output.
        root: Generated package root. Defaults to the directory being formatted.

    Raises:
        RuffNotFoundError: Ruff is not installed.
    """
    if not isinstance(path, Path):
        return

    ruff = find_ruff()
    options = [f'--config={RUFF_CONFIG_PATH}', '--no-cache']
    if quiet:
        options.append('--quiet')

    cwd = root or (path if path.is_dir() else path.parent)

    # per-file-ignores are matched against the path as given
    try:
        target = path.relative_to(cwd)
    except ValueError:
        target = path

    def run(*args: str) -> None:
        # check=False: `ruff check` exits non-zero on leftover unfixable lints, which is fine here
        subprocess.run([ruff, *args, *options, str(target)], cwd=cwd, check=False)  # noqa: S603

    run('format')
    run('check', '--fix')
    run('format')


def append_code(filepath: Path, code: str) -> None:
    _write_code(filepath, code, append=True)


def write_code(filepath: Path, code: str) -> None:
    _write_code(filepath, code)


def _write_code(filepath: Path, code: str, *, append: bool = False) -> None:
    filepath.parent.mkdir(exist_ok=True, parents=True)

    mode = 'w'
    if append:
        mode = 'a'

    with open(filepath, mode=mode, encoding='UTF-8') as f:
        f.write(code)


def normalize_name(name: str) -> str:
    """Bring a lexicon name to the form in which Python compares identifiers.

    Checks against reserved names need it: Python reads some other characters as plain letters.
    """
    return unicodedata.normalize('NFKC', name)


def to_identifier(name: str) -> str:
    """Turn a lexicon name into a valid Python identifier that is not a keyword.

    Mirrored for NSIDs by ``atproto_client.models.models_loader._to_module_name``, which locates the generated
    modules at runtime. Keep the two in sync!
    """
    identifier = ''.join(char if f'_{char}'.isidentifier() else '_' for char in normalize_name(name))
    if not identifier[:1].isidentifier():
        identifier = f'_{identifier}'
    if keyword.iskeyword(identifier):
        identifier = f'{identifier}_'

    return identifier


def to_pascal_case(parts: t.Iterable[str]) -> str:
    """Join name parts into a class name, dropping the characters an identifier can not hold."""
    words = [word for part in parts for word in re.split(r'[^a-zA-Z0-9]+', part) if word]
    return ''.join(word.capitalize() for word in words)


def to_comment_text(text: str) -> str:
    """Make the text safe to place after ``#``, where it neither ends the comment nor starts a directive of the docs."""
    line = ' '.join(text.split())
    line = ''.join(char for char in line if unicodedata.category(char) not in _CONTROL_AND_SURROGATE)
    return f'\\{line}' if line.startswith('..') else line


def to_docstring_text(text: str) -> str:
    """Make the text safe to place between triple double quotes."""
    return to_comment_text(text).replace('\\', '\\\\').replace('"""', '\\"\\"\\"')


def get_module_path_parts(nsid: NSID) -> t.List[str]:
    """Return the package path and the module name a lexicon is generated into."""
    module_name = to_identifier(convert_camel_case_to_snake_case(nsid.name))
    return [*(to_identifier(segment) for segment in nsid.segments[:-1]), module_name]


def get_file_path_parts(nsid: NSID) -> t.List[str]:
    *packages, module_name = get_module_path_parts(nsid)
    return [*packages, f'{module_name}.py']


def _get_plain_alias(nsid: NSID) -> str:
    return to_pascal_case([*nsid.segments[:-1], *camel_case_split(nsid.name)])


def _get_distinct_alias(nsid: NSID) -> str:
    # keeps the segment boundaries, which the plain alias loses: `a.bC` and `a.b.c` are both `ABC`
    parts = [*([segment] for segment in nsid.segments[:-1]), camel_case_split(nsid.name)]
    return '_'.join(to_pascal_case(part) for part in parts)


def _assign_aliases(alias: str, nsids: t.List[NSID], config: CodegenConfig) -> t.Dict[NSID, str]:
    """Give the alias to one of the lexicons that would have it, and distinct ones to the others."""

    def get_priority(nsid: NSID) -> t.Tuple[bool, bool, int, str]:
        is_foreign = not builder.is_base_module(alias, nsid, config)
        return is_foreign, '-' in str(nsid), len(nsid.segments), str(nsid)

    first, *rest = sorted(nsids, key=get_priority)
    if builder.get_base_module(alias, config) is None or builder.is_base_module(alias, first, config):
        return {first: alias, **{nsid: _get_distinct_alias(nsid) for nsid in rest}}

    return {nsid: _get_distinct_alias(nsid) for nsid in (first, *rest)}


def build_aliases(nsids: t.Iterable[NSID], config: t.Optional[CodegenConfig] = None) -> t.Dict[NSID, str]:
    """Map lexicons to the names their model modules are exposed under.

    Of the lexicons whose plain aliases collide only one keeps it: the one that has it in the base package,
    or else the one without hyphens and with the fewest segments. No other lexicon takes a name of the base package.
    """
    by_alias: t.Dict[str, t.List[NSID]] = {}
    for nsid in nsids:
        by_alias.setdefault(_get_plain_alias(nsid), []).append(nsid)

    aliases: t.Dict[NSID, str] = {}
    for alias, group in by_alias.items():
        aliases.update(_assign_aliases(alias, group, config or get_config()))

    _number_taken_aliases(aliases, config or get_config())
    return aliases


def _number_taken_aliases(aliases: t.Dict[NSID, str], config: CodegenConfig) -> None:
    used: t.Set[str] = set()

    def is_taken(alias: str, nsid: NSID) -> bool:
        is_in_base = builder.get_base_module(alias, config) is not None
        return alias in used or (is_in_base and not builder.is_base_module(alias, nsid, config))

    for nsid in sorted(aliases, key=lambda item: (aliases[item], str(item))):
        alias = aliases[nsid]
        number = 2
        while is_taken(aliases[nsid], nsid):
            aliases[nsid] = f'{alias}_{number}'
            number += 1

        used.add(aliases[nsid])


def _get_base_alias(nsid: NSID) -> str:
    """Return the alias of a lexicon of the base package. A plain alias if the package does not have it."""
    plain_alias = _get_plain_alias(nsid)
    candidates = (plain_alias, _get_distinct_alias(nsid))
    return next((alias for alias in candidates if builder.is_base_module(alias, nsid)), plain_alias)


def get_import_path(nsid: NSID) -> str:
    return builder.get_alias(nsid) or _get_base_alias(nsid)


def convert_camel_case_to_snake_case(string: str) -> str:
    s = re.sub('(.)([A-Z][a-z]+)', r'\1_\2', string)
    return re.sub('([a-z0-9])([A-Z])', r'\1_\2', s).lower()


def camel_case_split(string: str) -> t.List[str]:
    return ''.join(['_' + x if x.isupper() else x for x in string]).split('_')


def gen_description_by_camel_case_name(name: str) -> str:
    words = camel_case_split(name)
    words = [w.lower() for w in words]
    words[0] = words[0].capitalize()
    return ' '.join(words)


def sort_dict_by_key(d: t.Dict[str, _VT]) -> t.Dict[str, _VT]:
    return dict(sorted(d.items()))


def get_code_intent(level: int) -> str:
    return ' ' * 4 * level


def join_code(lines: t.List[str]) -> str:
    return '\n'.join(lines)


def get_sync_async_keywords(*, sync: bool) -> t.Tuple[str, str]:
    definition, call = 'async ', 'await '
    if sync:
        definition, call = '', ''

    return definition, call


def capitalize_first_symbol(string: str) -> str:
    if string and string[0].islower():
        chars = list(string[1:])
        chars.insert(0, string[0].upper())
        return ''.join(chars)

    return string


_CONTROL_AND_SURROGATE = frozenset({'Cc', 'Cs'})

#: Names every generated model module resolves annotations with. A class of the same name would replace them.
RESERVED_CLASS_NAMES = frozenset({'BlobRef', 'CIDType', 'Field', 'UnknownInputType', 'UnknownType'})


_RECORD_CLASS_NAMES = frozenset({'Record', 'GetRecordResponse', 'ListRecordsResponse', 'CreateRecordResponse'})
_METHOD_NAMES = frozenset({PARAMS_MODEL, PARAMS_DICT, SERVER_PARAMS_MODEL, ERROR_NAME_TYPE, METHOD_DESCRIPTOR})
#: Names a model module defines for the main definition of its lexicon, by the type of that definition.
_MODULE_CLASS_NAMES: t.Dict[str, t.FrozenSet[str]] = {
    LexDefinitionType.RECORD: _RECORD_CLASS_NAMES,
    LexDefinitionType.QUERY: _METHOD_NAMES | {OUTPUT_MODEL},
    LexDefinitionType.PROCEDURE: _METHOD_NAMES | {INPUT_MODEL, INPUT_DICT, SERVER_INPUT_MODEL, OUTPUT_MODEL},
    LexDefinitionType.SUBSCRIPTION: _METHOD_NAMES | {MESSAGE_TYPE},
}
_DEF_SUFFIX = 'Def'


def get_module_class_names(nsid: NSID) -> t.FrozenSet[str]:
    """Return the names the module of an emitted lexicon defines besides the ones of its definitions."""
    return _get_main_class_names(builder.get_defs(nsid).get('main'))


def _get_main_class_names(main: t.Optional[LexDefinition]) -> t.FrozenSet[str]:
    return _MODULE_CLASS_NAMES.get(main.type, frozenset()) if main is not None else frozenset()


def get_def_model_name(method_name: str, nsid: t.Optional[NSID] = None) -> str:
    """Return the class name of a definition.

    Args:
        method_name: Name of the definition.
        nsid: Lexicon of the definition. Given, the name is kept apart from the classes its module defines.
    """
    return _get_class_name(method_name, builder.get_defs(nsid).get('main') if nsid is not None else None)


def _get_class_name(def_name: str, main: t.Optional[LexDefinition]) -> str:
    name = to_identifier(capitalize_first_symbol(normalize_name(def_name)))
    if name.startswith('__'):
        # such names configure the module itself
        name = f'{_DEF_SUFFIX}{name}'
    if name in RESERVED_CLASS_NAMES:
        name = f'{name}_'

    if name in _get_main_class_names(main):
        name = f'{name}{_DEF_SUFFIX}'

    return name


def get_record_model_name(_: t.Optional[str] = None) -> str:
    return 'Record'


def get_model_path(nsid: NSID, method_name: str) -> str:
    is_main_record_model = method_name == 'Main' and builder.is_record(nsid)

    # edge case since we name classes "Record" for record types,
    # but references in schemes are still pointer to #main ("Main"),
    # so we need to rename Main to Record here
    model_name = get_record_model_name() if is_main_record_model else get_def_model_name(method_name)
    alias = get_import_path(nsid)

    if not builder.reference_model_exists(nsid, alias, model_name):
        config = get_config()
        where = 'the lexicons being generated'
        if not config.is_self_gen:
            where += f" or the installed '{config.base_package}' package"
        raise UnresolvedReferenceError(
            f"'{nsid}' (model '{model_name}') is referenced but not found in {where}. "
            'Add its lexicon to the lexicon directory.'
        )

    return f'models.{alias}.{model_name}'


_REFERENCED_DEFINITIONS = (
    LexArray,
    LexBlob,
    LexBoolean,
    LexBytes,
    LexCidLink,
    LexInteger,
    LexObject,
    LexRecord,
    LexString,
    LexToken,
)


def get_ref_nsid(nsid: NSID, ref: str) -> NSID:
    """Return the lexicon that a reference of another one points to."""
    ref_nsid = ref.split('#', 1)[0]
    return NSID.from_str(ref_nsid) if ref_nsid else nsid


def get_emitted_def(nsid: NSID, ref: str) -> t.Optional[LexDefinition]:
    """Return the definition a reference names. :obj:`None` if it is not in the emitted lexicons."""
    # a reference that ends with `#` names nothing
    def_name = ref.partition('#')[2] if '#' in ref else 'main'
    return builder.get_defs(get_ref_nsid(nsid, ref)).get(def_name)


def _check_emitted_def_exists(nsid: NSID, ref: str) -> None:
    target = get_ref_nsid(nsid, ref)
    if target not in builder.emitted_nsids(get_config()):
        return

    definition = get_emitted_def(nsid, ref)
    if definition is None:
        raise UnresolvedReferenceError(f"'{ref}' names a definition that '{target}' does not have.")
    if not isinstance(definition, _REFERENCED_DEFINITIONS):
        raise UnresolvedReferenceError(f"'{ref}' names a {definition.type}, which is not a type.")


def resolve_ref(nsid: NSID, ref: str) -> t.Optional[str]:
    """Return the path to the model a reference names.

    Returns:
        :obj:`None` if the reference can not be resolved and the run skips invalid input.

    Raises:
        UnresolvedReferenceError: The reference can not be resolved and the run is strict.
    """
    try:
        _check_emitted_def_exists(nsid, ref)
        return _resolve_nsid_ref(nsid, ref)[0]
    except InvalidNsidError as e:
        error = UnresolvedReferenceError(f"'{ref}' is not a reference.")
        error.__cause__ = e
    except UnresolvedReferenceError as e:
        error = e

    if not get_config().skip_invalid:
        raise UnresolvedReferenceError(f"'{nsid}' has an unresolved reference: {error}") from error

    warn(f"Unresolved reference '{ref}' in {nsid}: {error}")
    return None


def _resolve_nsid_ref(nsid: NSID, ref: str, *, local: bool = False) -> t.Tuple[str, str]:
    """Return the path to the model and model name."""
    if '#' in ref:
        ref_nsid_str, def_name = ref.split('#', 1)

        try:
            ref_nsid = NSID.from_str(ref_nsid_str)
        except InvalidNsidError:
            ref_nsid = nsid
            if local:
                def_name = get_def_model_name(def_name, nsid)
                return def_name, def_name

        def_name = get_def_model_name(def_name, ref_nsid)
        return get_model_path(ref_nsid, def_name), def_name
    ref_nsid = NSID.from_str(ref)
    def_name = get_def_model_name(nsid.name)

    if local:
        return def_name, def_name

    # FIXME(MarshalX): Is it works well? ;d
    return get_model_path(ref_nsid, 'Main'), def_name


def find_equal_name(definitions: t.Dict[str, LexDefinition]) -> t.Optional[str]:
    """Find a definition whose class would replace the one of another definition of the lexicon."""
    main = definitions.get('main')
    return find_repeated(definitions, lambda name: _get_class_name(name, main))


def find_repeated(names: t.Iterable[str], convert: t.Callable[[str], str]) -> t.Optional[str]:
    """Find a name that is converted to the same one as a name before it."""
    seen: t.Set[str] = set()
    for name in names:
        converted = convert(name)
        if converted in seen:
            return name
        seen.add(converted)

    return None
