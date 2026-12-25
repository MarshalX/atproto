import keyword
import re
import typing as t

if t.TYPE_CHECKING:
    from types import ModuleType

# Public helpers re-exports. Exposed lazily so that importing the models package
# does not pull in atproto_client.models.utils (and its record-type database) eagerly.
_UTILS_EXPORTS = frozenset(
    {
        'create_strong_ref',
        'get_model_as_dict',
        'get_model_as_json',
        'get_or_create',
        'is_record_type',
    }
)

# Names of a method module that only a server uses. They live in a module next to it.
_SERVER_EXPORTS = frozenset({'ErrorName', 'Main', 'Message', 'ServerData', 'ServerParams'})

_NOT_REBUILT_CLASSES = {
    'BaseModel',
    'ModelBase',
    'ParamsModelBase',
    'DataModelBase',
    'ResponseModelBase',
    'UnknownDict',
    'DotDict',
    'UnknownRecord',
    'RecordModelBase',
    'BlobRef',
    'CID',
}


def _get_forward_ref_namespace(models_root: t.Optional['ModuleType'] = None) -> t.Dict[str, t.Any]:
    """Return the names required to resolve the string forward references used across models.

    Generated model modules import these only under ``typing.TYPE_CHECKING`` (to keep imports
    cheap and to avoid eagerly loading the whole package), so they are absent from the module
    namespace at runtime. They have to be injected back so that pydantic can resolve the string
    forward references when it builds a model's schema.

    Args:
        models_root: Package that ``models.<Alias>`` resolves against. Defaults to the SDK's own.
    """
    from atproto_core.cid import CIDType

    from atproto_client import models as sdk_models
    from atproto_client.models import dot_dict
    from atproto_client.models.blob_ref import BlobRef
    from atproto_client.models.unknown_type import UnknownInputType, UnknownType

    return {
        'models': models_root if models_root is not None else sdk_models,
        'dot_dict': dot_dict,
        'BlobRef': BlobRef,
        'UnknownType': UnknownType,
        'UnknownInputType': UnknownInputType,
        'CIDType': CIDType,
    }


def _nsid_name_to_module_name(name: str) -> str:
    # The NSID name segment is camelCase the generated module file is snake_case.
    # Mirrors atproto_codegen.utils.convert_camel_case_to_snake_case, which decides the module filenames.
    # Keep the two in sync!
    s = re.sub('(.)([A-Z][a-z]+)', r'\1_\2', name)
    return re.sub('([a-z0-9])([A-Z])', r'\1_\2', s).lower()


def _to_module_name(name: str) -> str:
    # NSID segments may hold hyphens, start with a digit, or be Python keywords.
    # Mirrors atproto_codegen.utils.to_identifier, which decides the module and package names.
    # Keep the two in sync!
    module_name = re.sub(r'\W', '_', name)
    if not module_name or module_name[0].isdigit():
        module_name = f'_{module_name}'
    if keyword.iskeyword(module_name):
        module_name = f'{module_name}_'

    return module_name


def _module_path_from_nsid(package_name: str, nsid: str) -> str:
    *namespace, name = nsid.split('.')
    module_name = _to_module_name(_nsid_name_to_module_name(name))
    return '.'.join([package_name, *(_to_module_name(segment) for segment in namespace), module_name])


def _model_aliases(package: 'ModuleType') -> t.List[str]:
    ids = package.__dict__.get('ids')
    if ids is None:
        return []

    # the entries that the registry inherits are permission sets, which have no model module
    return [alias for alias in vars(type(ids)) if not alias.startswith('_')]


def make_lazy_accessors(
    package_name: str,
    fallback: t.Optional[str] = None,
) -> 't.Tuple[t.Callable[[str], t.Any], t.Callable[[], t.List[str]]]':
    """Build ``__getattr__``/``__dir__`` for the lazily-loaded models package.

    Resolved attributes are cached on the package, so each accessor runs at most once per name.

    Args:
        package_name: The models package these accessors belong to.
        fallback: Models package to defer to for names this one does not define.
    """
    import importlib

    def __getattr__(name: str) -> t.Any:
        package = importlib.import_module(package_name)

        if name in _model_aliases(package):
            nsid = getattr(package.__dict__['ids'], name)
            module = importlib.import_module(_module_path_from_nsid(package_name, nsid))
            prepare_model_module(module, package)
            package.__dict__[name] = module
            return module

        if name in _UTILS_EXPORTS:
            utils = importlib.import_module(f'{fallback or package_name}.utils')
            value = getattr(utils, name)
            package.__dict__[name] = value
            return value

        # dunders are import machinery probing the module, never an alias
        if fallback is not None and not name.startswith('_'):
            value = getattr(importlib.import_module(fallback), name)
            package.__dict__[name] = value
            return value

        raise AttributeError(f'module {package_name!r} has no attribute {name!r}')

    def __dir__() -> t.List[str]:
        package = importlib.import_module(package_name)
        names = {*package.__dict__, *_model_aliases(package), *_UTILS_EXPORTS}
        if fallback is not None:
            names.update(dir(importlib.import_module(fallback)))

        return sorted(names)

    return __getattr__, __dir__


def make_server_accessor(module_name: str) -> t.Callable[[str], t.Any]:
    """Build ``__getattr__`` of a method module, which loads the definitions for servers on first access.

    Args:
        module_name: The generated module this accessor belongs to.
    """
    import importlib

    def __getattr__(name: str) -> t.Any:
        if name in _SERVER_EXPORTS:
            package_name, _, own_name = module_name.rpartition('.')
            server_module = importlib.import_module(f'{package_name}._{own_name}')
            prepare_model_module(server_module)
            if name in vars(server_module):
                value: object = getattr(server_module, name)
                setattr(importlib.import_module(module_name), name, value)
                return value

        raise AttributeError(f'module {module_name!r} has no attribute {name!r}')

    return __getattr__


def prepare_model_module(module: 'ModuleType', models_root: t.Optional['ModuleType'] = None) -> None:
    """Inject the forward-reference namespace into a freshly imported generated model module.

    Pydantic resolves the string forward references against the module's globals when it (lazily) builds
    each model's schema on first validation, so the names must be present there.

    Args:
        module: The freshly imported generated model module.
        models_root: Package that ``models.<Alias>`` resolves against. Defaults to the SDK's own.
    """
    module_dict = vars(module)
    for name, value in _get_forward_ref_namespace(models_root).items():
        module_dict.setdefault(name, value)


def _iter_rebuildable_models(module: 'ModuleType') -> t.Iterator[t.Any]:
    for name, value in vars(module).items():
        if name.startswith('_') or name in _NOT_REBUILT_CLASSES:
            continue

        if hasattr(value, 'model_rebuild'):
            yield value


def load_models(package_name: t.Optional[str] = None) -> None:
    """Eagerly import and rebuild every generated model.

    Models are imported and built lazily on first access, so calling this is optional. Use it to
    pay the (one-time) cost up-front instead of on first use, e.g. before forking worker processes
    or to avoid a latency spike on the first request.

    Args:
        package_name: Models package to load. Defaults to the SDK's own.
    """
    import importlib

    from atproto_client.models.blob_ref import BlobRef

    models = importlib.import_module(package_name) if package_name else importlib.import_module('atproto_client.models')

    package_name = models.__name__
    module_paths = {
        _module_path_from_nsid(package_name, getattr(models.ids, alias)) for alias in _model_aliases(models)
    }

    modules = []
    for module_path in sorted(module_paths):
        module = importlib.import_module(module_path)
        prepare_model_module(module, models)
        modules.append(module)

    BlobRef.model_rebuild()

    seen_ids: t.Set[int] = set()
    for module in modules:
        for model in _iter_rebuildable_models(module):
            if id(model) in seen_ids:
                continue

            seen_ids.add(id(model))
            model.model_rebuild()
