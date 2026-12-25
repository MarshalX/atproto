import importlib
import typing as t
from pathlib import Path

from atproto_core.nsid import NSID
from atproto_lexicon.models import (
    LexObject,
    LexRef,
    LexRefUnion,
    LexXrpcParameters,
    LexXrpcProcedure,
    LexXrpcQuery,
)

from atproto_codegen.config import CodegenConfig, get_config, use_config
from atproto_codegen.consts import (
    DISCLAIMER,
    INPUT_DICT,
    INPUT_MODEL,
    OUTPUT_MODEL,
    PARAMS_DICT,
    PARAMS_MODEL,
)
from atproto_codegen.diagnostics import warn
from atproto_codegen.exceptions import UnresolvedReferenceError
from atproto_codegen.namespaces.builder import (
    MethodInfo,
    NamespaceNode,
    ProcedureInfo,
    QueryInfo,
    RecordInfo,
    build_namespaces,
)
from atproto_codegen.record_templates import (
    RECORD_CREATE_METHOD_TEMPLATE,
    RECORD_DELETE_METHOD_TEMPLATE,
    RECORD_GET_METHOD_TEMPLATE,
    RECORD_LIST_METHOD_TEMPLATE,
)
from atproto_codegen.utils import (
    convert_camel_case_to_snake_case,
    format_code,
    gen_description_by_camel_case_name,
    get_import_path,
    get_sync_async_keywords,
    join_code,
    resolve_ref,
    sort_dict_by_key,
    to_docstring_text,
    to_identifier,
    to_pascal_case,
    write_code,
)
from atproto_codegen.utils import get_code_intent as _

_NAMESPACES_SYNC_FILENAME = 'sync_ns.py'
_NAMESPACES_ASYNC_FILENAME = 'async_ns.py'

_NAMESPACE_SUFFIX = 'Namespace'
_RECORD_SUFFIX = 'Record'

#: Names that the annotations of methods use. A method of the same name would replace them in the class body.
_ANNOTATION_NAMES = frozenset({'models', 't'})


def _join_name_parts(path_parts: t.List[str]) -> str:
    # `a-b` and `a.b` would have the same name otherwise, and one class would replace the other
    separator = '_' if any('-' in part for part in path_parts) else ''
    return separator.join(to_pascal_case([part]) for part in path_parts)


def get_namespace_name(path_parts: t.List[str]) -> str:
    return _join_name_parts(path_parts) + _NAMESPACE_SUFFIX


def get_record_name(path_parts: t.List[str]) -> str:
    return _join_name_parts(path_parts) + _RECORD_SUFFIX


def _get_body_model_path(nsid: NSID, ref: str) -> str:
    model_path = resolve_ref(nsid, ref)
    if model_path is None:
        raise UnresolvedReferenceError(f"'{ref}' is the body of '{nsid}' and can not be left out.")

    return model_path


def _get_skip_reason(method_info: MethodInfo) -> t.Optional[str]:
    """Return why a method can not be generated, or :obj:`None` if it can."""
    definition = method_info.definition
    bodies = [definition.output]
    if isinstance(definition, LexXrpcProcedure):
        bodies.append(definition.input)

    for body in bodies:
        schema = body.schema_ if body else None
        if isinstance(schema, LexRefUnion):
            return 'its body is a union, which is not supported yet'
        if isinstance(schema, LexRef) and resolve_ref(method_info.nsid, schema.ref) is None:
            return f"its body '{schema.ref}' is not available"

    return None


def _filter_generatable_methods(methods: t.List[MethodInfo]) -> t.List[MethodInfo]:
    """Leave out the methods that can not be generated if the run skips invalid input. A strict run fails on them."""
    if not get_config().skip_invalid:
        return methods

    generatable = []
    for method_info in methods:
        reason = _get_skip_reason(method_info)
        if reason:
            warn(f'Skipped method {method_info.nsid}: {reason}')
        else:
            generatable.append(method_info)

    return generatable


def _get_namespace_imports(*, sync: bool) -> str:
    config = get_config()
    base = config.base_package

    lines = [
        DISCLAIMER,
        'import typing as t',
        '',
        f'from {config.package} import models',
        f'from {base}.models.utils import get_or_create, get_response_model',
        f'from {base}.namespaces.base import AsyncRecordBase, AsyncNamespaceBase, NamespaceBase, RecordBase',
        '',
        'if t.TYPE_CHECKING:',
        f'{_(1)}from {base}.namespaces.base import AsyncXrpcClient, XrpcClient',
    ]
    if not config.is_self_gen:
        module_name = _get_namespaces_module_name(sync=sync)
        lines.insert(-2, f'from {base}.namespaces import {module_name} as {_get_base_namespaces_alias(sync=sync)}')

    return join_code(lines)


def _get_base_namespaces_alias(*, sync: bool) -> str:
    return f'base_{_get_namespaces_module_name(sync=sync)}'


def _get_namespaces_module_name(*, sync: bool) -> str:
    return (_NAMESPACES_SYNC_FILENAME if sync else _NAMESPACES_ASYNC_FILENAME)[:-3]


def _base_package_has_namespace(class_name: str, *, sync: bool) -> bool:
    """Return whether the package the generated code builds on defines a namespace of the same name."""
    config = get_config()
    if config.is_self_gen:
        return False

    module_name = _get_namespaces_module_name(sync=sync)
    namespaces = importlib.import_module(f'{config.base_package}.namespaces.{module_name}')
    return hasattr(namespaces, class_name)


def _get_namespace_class_def(name_parts: t.List[str], *, sync: bool, is_record: bool = False) -> str:
    class_name = get_namespace_name(name_parts)

    base_classes = []
    if is_record:
        # the NSID is both a record and the namespace of other lexicons, so one attribute serves both
        base_classes.append(get_record_name(name_parts))
    if _base_package_has_namespace(class_name, sync=sync):
        # extend the namespace of the base package, so that attaching this one does not hide its content
        base_classes.append(f'{_get_base_namespaces_alias(sync=sync)}.{class_name}')
    if not base_classes:
        base_classes.append('NamespaceBase' if sync else 'AsyncNamespaceBase')

    lines = [f'class {class_name}({", ".join(base_classes)}):']

    return join_code(lines)


def _get_record_class_def(name_parts: t.List[str], *, sync: bool) -> str:
    base_class = 'RecordBase' if sync else 'AsyncRecordBase'
    lines = [f'class {get_record_name(name_parts)}({base_class}):']

    return join_code(lines)


def _get_init_method(
    sub_namespaces: t.List[str],
    *,
    sync: bool,
    parent_nodes: t.List[str],
    record_names: t.Optional[t.List[str]] = None,
) -> str:
    record_names = record_names or []
    if not sub_namespaces and not record_names:
        return ''

    client_typehint = "'XrpcClient'" if sync else "'AsyncXrpcClient'"
    lines = [f'{_(1)}def __init__(self, client: {client_typehint}) -> None:', f'{_(2)}super().__init__(client)']

    for sub_namespace in sub_namespaces:
        namespace_name = get_namespace_name([*parent_nodes, sub_namespace])
        lines.append(f'{_(2)}self.{to_identifier(sub_namespace)} = {namespace_name}(self._client)')
    for record_name in record_names:
        record_class_name = get_record_name([*parent_nodes, record_name])
        lines.append(f'{_(2)}self.{to_identifier(record_name)} = {record_class_name}(self._client)')

    return join_code(lines)


def _get_method_docstring(method_info: MethodInfo) -> str:
    method_desc = to_docstring_text(method_info.definition.description or '')
    if not method_desc:
        method_desc = f'{gen_description_by_camel_case_name(method_info.name)}.'
    if method_desc[-1] not in {'.', '?', '!'}:
        method_desc += '.'

    doc_string = [f'{_(2)}"""{method_desc}', '', f'{_(2)}Args:']

    presented_args = _get_namespace_method_signature_args_names(method_info.definition)
    if 'params' in presented_args:
        doc_string.append(f'{_(3)}params: Parameters.')
    if 'data_schema' in presented_args:
        doc_string.append(f'{_(3)}data: Input data.')
    if 'data_schema_ref' in presented_args:
        doc_string.append(f'{_(3)}data: Input data (reference).')
    if 'data_alias' in presented_args:
        doc_string.append(f'{_(3)}data: Input data alias.')

    doc_string.append(f'{_(3)}**kwargs: Arbitrary arguments to HTTP request.')
    doc_string.append('')

    doc_string.append(f'{_(2)}Returns:')

    return_type, __ = _get_namespace_method_return_type(method_info)

    return_type_desc = 'Output model'
    if return_type == 'bool':
        return_type_desc = 'Success status'

    doc_string.append(f'{_(3)}:obj:`{return_type}`: {return_type_desc}.')
    doc_string.append('')

    doc_string.append(f'{_(2)}Raises:')
    doc_string.append(f'{_(3)}:class:`atproto.exceptions.AtProtocolError`: Base exception.')

    doc_string.append(f'{_(2)}"""')
    doc_string.append('')

    return join_code(doc_string)


@t.overload
def _get_namespace_method_body(method_info: ProcedureInfo, *, sync: bool) -> str: ...


@t.overload
def _get_namespace_method_body(method_info: QueryInfo, *, sync: bool) -> str: ...


def _get_namespace_method_body(method_info: MethodInfo, *, sync: bool) -> str:
    __, c = get_sync_async_keywords(sync=sync)

    lines = [_get_method_docstring(method_info)]

    presented_args = _get_namespace_method_signature_args_names(method_info.definition)
    presented_args.remove('self')

    def _override_arg_line(name: str, model_name: str) -> str:
        model_path = f'models.{get_import_path(method_info.nsid)}.{model_name}'
        return f'{_(2)}{name}_model = get_or_create({name}, {model_path})'

    definition = method_info.definition
    input_body = definition.input if isinstance(definition, LexXrpcProcedure) else None

    invoke_args = [f"'{method_info.nsid}'"]

    if 'params' in presented_args:
        invoke_args.append('params=params_model')
        lines.append(_override_arg_line('params', PARAMS_MODEL))
    if 'data_schema' in presented_args:
        invoke_args.append('data=data_model')
        lines.append(_override_arg_line('data', INPUT_MODEL))
    if input_body and isinstance(input_body.schema_, LexRef):  # special case
        invoke_args.append('data=data_model')
        model_path = _get_body_model_path(method_info.nsid, input_body.schema_.ref)
        lines.append(f'{_(2)}data_model = get_or_create(data, {model_path})')
    if 'data_alias' in presented_args:
        invoke_args.append('data=data')
    if input_body and input_body.encoding:
        invoke_args.append(f'input_encoding={input_body.encoding!r}')
    if definition.output and definition.output.encoding:
        invoke_args.append(f'output_encoding={definition.output.encoding!r}')

    invoke_args.append('**kwargs')
    invoke_args_str = ', '.join(invoke_args)

    method_name = 'invoke_query'
    if isinstance(definition, LexXrpcProcedure):
        method_name = 'invoke_procedure'

    lines.append(f'{_(2)}response = {c}self._client.{method_name}({invoke_args_str})')

    return_type, __ = _get_namespace_method_return_type(method_info)
    lines.append(f'{_(2)}return get_response_model(response, {return_type})')

    return join_code(lines)


def _get_namespace_method_signature_arg(
    name: str, nsid: NSID, model_name: t.Union[t.List[str], str], *, optional: bool, alias: bool = False
) -> str:
    if alias:
        return f"{name}: 'models.{get_import_path(nsid)}.{model_name}'"

    default_value = ''
    type_hint = (
        f"t.Union[dict, 'models.{get_import_path(nsid)}.{model_name}']"
        if isinstance(model_name, str)
        else 't.Union[' + ', '.join(f'models.{get_import_path(nsid)}.{i}' for i in model_name) + ']'
    )
    if optional:
        type_hint = f't.Optional[{type_hint}]'
        default_value = ' = None'

    return f'{name}: {type_hint}{default_value}'


def _get_namespace_method_signature_args_names(definition: t.Union[LexXrpcProcedure, LexXrpcQuery]) -> t.Set[str]:
    args = {'self'}
    if definition.parameters:
        args.add('params')

    if isinstance(definition, LexXrpcProcedure) and definition.input:
        if definition.input.schema_ and isinstance(definition.input.schema_, LexObject):
            args.add('data_schema')
        elif definition.input.schema_ and isinstance(definition.input.schema_, LexRef):
            args.add('data_schema_ref')
        else:
            args.add('data_alias')

        if definition.input.encoding:
            args.add('input_encoding')

    if definition.output and definition.output.encoding:
        args.add('output_encoding')

    return args


def _get_namespace_method_signature_args(method_info: MethodInfo) -> str:
    args = ['self']
    optional_args = []

    def _add_arg(arg_def: str, *, optional: bool) -> None:
        if optional:
            optional_args.append(arg_def)
        else:
            args.append(arg_def)

    def is_optional_arg(lex_obj: t.Union[LexObject, LexXrpcParameters]) -> bool:
        return lex_obj.required is None or len(lex_obj.required) == 0

    if method_info.definition.parameters:
        params = method_info.definition.parameters
        is_optional = is_optional_arg(params)

        arg = _get_namespace_method_signature_arg(
            'params', method_info.nsid, [PARAMS_MODEL, PARAMS_DICT], optional=is_optional
        )
        _add_arg(arg, optional=is_optional)

    if isinstance(method_info, ProcedureInfo) and method_info.definition.input:
        schema = method_info.definition.input.schema_
        if schema:
            if isinstance(schema, LexObject):
                is_optional = is_optional_arg(schema)
                arg = _get_namespace_method_signature_arg(
                    'data', method_info.nsid, [INPUT_MODEL, INPUT_DICT], optional=is_optional
                )
                _add_arg(arg, optional=is_optional)
            elif isinstance(schema, LexRef):
                model_path = _get_body_model_path(method_info.nsid, schema.ref)
                # there is no info about the requirement of LexRef ??? why
                _add_arg(f'data: {model_path}', optional=False)
            else:
                raise ValueError(f'Bad type {type(schema)}')  # probably LexRefUnion
        else:
            arg = _get_namespace_method_signature_arg('data', method_info.nsid, INPUT_MODEL, optional=False, alias=True)
            _add_arg(arg, optional=False)

    args.extend(optional_args)
    args.append('**kwargs: t.Any')
    return ', '.join(args)


def _get_namespace_method_return_type(method_info: MethodInfo) -> t.Tuple[str, bool]:
    if method_info.definition.output and isinstance(method_info.definition.output.schema_, LexRef):
        ref_class = _get_body_model_path(method_info.nsid, method_info.definition.output.schema_.ref)
        return ref_class, True

    is_model = False
    return_type = 'bool'  # return success of response
    if method_info.definition.output:
        # example of methods without response: app.bsky.graph.muteActor, app.bsky.graph.muteActor
        is_model = True
        return_type = f'models.{get_import_path(method_info.nsid)}.{OUTPUT_MODEL}'

    return return_type, is_model


def _get_namespace_method_signature(method_info: MethodInfo, *, sync: bool) -> str:
    d, __ = get_sync_async_keywords(sync=sync)

    name = to_identifier(convert_camel_case_to_snake_case(method_info.name))
    if name in _ANNOTATION_NAMES:
        name = f'{name}_'

    args = _get_namespace_method_signature_args(method_info)
    return_type, is_model = _get_namespace_method_return_type(method_info)

    if is_model:
        return_type = f"'{return_type}'"

    return f'{_(1)}{d}def {name}({args}) -> {return_type}:'


def _get_namespace_methods_block(methods_info: t.List[MethodInfo], sync: bool) -> str:
    lines = []

    methods_info.sort(key=lambda e: e.name)
    for method_info in methods_info:
        lines.append(_get_namespace_method_signature(method_info, sync=sync))
        lines.append(_get_namespace_method_body(method_info, sync=sync))

    return join_code(lines)


def _get_record_methods_block(record_info: RecordInfo, sync: bool) -> str:
    d, c = get_sync_async_keywords(sync=sync)

    lines = []

    for method_template in [
        RECORD_GET_METHOD_TEMPLATE,
        RECORD_LIST_METHOD_TEMPLATE,
        RECORD_CREATE_METHOD_TEMPLATE,
        RECORD_DELETE_METHOD_TEMPLATE,
    ]:
        lines.append(
            method_template.format(
                record_import=get_import_path(record_info.nsid), collection=record_info.nsid, d=d, c=c
            )
        )

    return join_code(lines)


def _get_record_class(records_info: t.List[RecordInfo], sync: bool) -> str:
    lines = []

    for record_info in records_info:
        lines.append(_get_record_class_def(record_info.nsid.segments, sync=sync))
        lines.append(_get_record_methods_block(record_info, sync=sync))

    return join_code(lines)


def _generate_namespace_in_output(
    namespace_tree: NamespaceNode, output: t.List[str], *, sync: bool, parent_nodes: t.List[str]
) -> None:
    sibling_record_names = {info.name for info in namespace_tree.objects if isinstance(info, RecordInfo)}

    for node_name, sub_node in sort_dict_by_key(namespace_tree.children).items():
        nodes_path = [*parent_nodes, node_name]

        records = [info for info in sub_node.objects if isinstance(info, RecordInfo)]
        methods = _filter_generatable_methods(
            [info for info in sub_node.objects if isinstance(info, (ProcedureInfo, QueryInfo))]
        )

        if records:
            output.append(_get_record_class(records, sync=sync))

        output.append(_get_namespace_class_def(nodes_path, sync=sync, is_record=node_name in sibling_record_names))

        sub_namespace_names = list(sort_dict_by_key(sub_node.children).keys())
        record_names = sorted(record.name for record in records if record.name not in sub_node.children)
        output.append(
            _get_init_method(sub_namespace_names, sync=sync, parent_nodes=nodes_path, record_names=record_names)
        )

        if methods:
            output.append(_get_namespace_methods_block(methods, sync=sync))
        elif not sub_namespace_names and not record_names:
            output.append(f'{_(1)}pass')

        if sub_node.children:
            _generate_namespace_in_output(sub_node, output, sync=sync, parent_nodes=nodes_path)


def _generate_raw_client(namespace_tree: NamespaceNode, config: CodegenConfig, *, sync: bool) -> None:
    """Generate the client that exposes every root namespace."""
    base = config.base_package
    ns_module = _NAMESPACES_SYNC_FILENAME[:-3] if sync else _NAMESPACES_ASYNC_FILENAME[:-3]
    class_name = 'ClientRaw' if sync else 'AsyncClientRaw'
    base_class = 'ClientBase' if sync else 'AsyncClientBase'

    roots = sorted(namespace_tree.children)

    lines = [
        DISCLAIMER,
        'import typing as t',
        '',
        f'from {base}.client.base import {base_class}',
        f'from {base}.namespaces import {ns_module}',
        '',
        '',
        f'class {class_name}({base_class}):',
        f'{_(1)}"""Group all root namespaces."""',
        '',
    ]
    lines.extend(f"{_(1)}{to_identifier(root)}: '{ns_module}.{get_namespace_name([root])}'" for root in roots)
    lines.extend(
        [
            '',
            f'{_(1)}def __init__(self, *args: t.Any, **kwargs: t.Any) -> None:',
            f'{_(2)}super().__init__(*args, **kwargs)',
            '',
        ]
    )
    lines.extend(f'{_(2)}self.{to_identifier(root)} = {ns_module}.{get_namespace_name([root])}(self)' for root in roots)

    filename = 'raw.py' if sync else 'async_raw.py'
    filepath = config.output_dir.joinpath('client', filename)
    write_code(filepath, join_code(lines))
    format_code(filepath, root=config.output_dir)


def _generate_custom_client(namespace_tree: NamespaceNode, config: CodegenConfig, *, sync: bool) -> None:
    """Generate a client that adds the package's root namespaces to the SDK's own."""
    base = config.base_package
    ns_module = _NAMESPACES_SYNC_FILENAME[:-3] if sync else _NAMESPACES_ASYNC_FILENAME[:-3]
    prefix = '' if sync else 'Async'
    sdk_client = f'{prefix}Client'

    roots = sorted(namespace_tree.children)
    package_class = to_pascal_case(config.package.split('_'))
    class_name = f'{prefix}{package_class}Client'

    lines = [
        DISCLAIMER,
        'import typing as t',
        '',
        f'from {base} import {sdk_client}',
        f'from {config.package}.namespaces import {ns_module}',
        '',
        '',
        f'def attach_{"" if sync else "async_"}namespaces(client: t.Any) -> None:',
        f'{_(1)}"""Add this package\'s root namespaces to an existing client."""',
    ]
    lines.extend(
        f'{_(1)}client.{to_identifier(root)} = {ns_module}.{get_namespace_name([root])}(client)' for root in roots
    )
    lines.extend(
        [
            '',
            '',
            f'class {class_name}({sdk_client}):',
            f'{_(1)}"""{sdk_client} with the root namespaces of this package."""',
            '',
        ]
    )
    lines.extend(f"{_(1)}{to_identifier(root)}: '{ns_module}.{get_namespace_name([root])}'" for root in roots)
    lines.extend(
        [
            '',
            f'{_(1)}def __init__(self, *args: t.Any, **kwargs: t.Any) -> None:',
            f'{_(2)}super().__init__(*args, **kwargs)',
            f'{_(2)}attach_{"" if sync else "async_"}namespaces(self)',
        ]
    )

    filename = 'client.py' if sync else 'async_client.py'
    filepath = config.output_dir.joinpath(filename)
    write_code(filepath, join_code(lines))
    format_code(filepath, root=config.output_dir)


def generate_namespaces(
    config: t.Optional[CodegenConfig] = None,
    output_dir: t.Optional[Path] = None,
    async_filename: t.Optional[str] = None,
    sync_filename: t.Optional[str] = None,
    with_client: bool = True,
) -> None:
    with use_config(config or get_config()) as active:
        writes_sdk_namespaces = output_dir is None or output_dir.resolve() == active.namespaces_output_dir.resolve()
        output_dir = output_dir or active.namespaces_output_dir
        async_filename = async_filename or _NAMESPACES_ASYNC_FILENAME
        sync_filename = sync_filename or _NAMESPACES_SYNC_FILENAME

        namespace_tree = build_namespaces(active)

        for sync in (True, False):
            generated_code_lines_buffer: t.List[str] = []
            _generate_namespace_in_output(namespace_tree, generated_code_lines_buffer, sync=sync, parent_nodes=[])

            code = join_code([_get_namespace_imports(sync=sync), *generated_code_lines_buffer])

            filename = sync_filename if sync else async_filename
            write_code(output_dir.joinpath(filename), code)

        if not active.is_self_gen:
            write_code(output_dir.joinpath('__init__.py'), DISCLAIMER)

        format_code(output_dir, root=active.output_dir)

        for sync in (True, False):
            if not active.is_self_gen:
                if with_client:
                    _generate_custom_client(namespace_tree, active, sync=sync)
            elif writes_sdk_namespaces:
                # the raw client imports the namespaces from their SDK location, so it follows only those
                _generate_raw_client(namespace_tree, active, sync=sync)
