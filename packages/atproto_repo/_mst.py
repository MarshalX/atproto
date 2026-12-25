"""Merkle search tree (MST) of a repository."""

import hashlib
import re
import typing as t

from atproto_core.cid import CID

from atproto_repo.exceptions import InvalidTreeError

ReadBlock = t.Callable[[CID], t.Any]

_KEY: t.Final = re.compile(r'[a-zA-Z0-9_~\-:.]+/[a-zA-Z0-9_~\-:.]+')
_MAX_KEY_LEN: t.Final = 1024
_HASH_BITS: t.Final = 256


def key_layer(key: bytes) -> int:
    """Get the layer of a key: the leading zero bits of its sha256, counted in pairs."""
    digest = hashlib.sha256(key).digest()
    zeros = _HASH_BITS - int.from_bytes(digest, 'big').bit_length()

    return zeros // 2


def is_valid_key(key: str) -> bool:
    return len(key) <= _MAX_KEY_LEN and _KEY.fullmatch(key) is not None


class NodeData(t.NamedTuple):
    """Checked content of a node. The subtree at an index holds the keys before the key at that index."""

    layer: int
    keys: t.List[str]
    values: t.List[CID]
    subtrees: t.List[t.Optional[CID]]  # one more than keys


def parse_node(cid: CID, data: t.Any, expected_layer: t.Optional[int]) -> NodeData:
    """Check a node on its own: its shape, the order of its keys and their layer.

    Args:
        cid: CID of the node, for errors.
        data: Decoded block.
        expected_layer: Layer that the parent implies. None for the root.

    Raises:
        :class:`atproto_repo.exceptions.InvalidTreeError`: If the node is malformed.
    """
    if not _is_node(data):
        raise InvalidTreeError(f'Block {cid} is not an MST node')

    keys = _decode_keys(cid, data['e'])
    layer = _check_layer(cid, keys, expected_layer, has_left=data['l'] is not None)
    subtrees = [data['l'], *(entry['t'] for entry in data['e'])]
    if layer == 0 and any(subtree is not None for subtree in subtrees):
        raise InvalidTreeError(f'MST node {cid} has a subtree below layer 0')

    return NodeData(layer, keys, [entry['v'] for entry in data['e']], subtrees)


def _decode_keys(cid: CID, entries: t.List[t.Dict[str, t.Any]]) -> t.List[str]:
    keys: t.List[str] = []
    previous = ''
    for entry in entries:
        if not 0 <= entry['p'] <= len(previous):
            raise InvalidTreeError(f'MST node {cid} has a prefix length out of range')

        key = previous[: entry['p']] + entry['k'].decode('ascii', errors='replace')
        if not is_valid_key(key):
            raise InvalidTreeError(f'Not a valid MST key: {key}')
        if key <= previous:
            raise InvalidTreeError(f'MST node {cid} has keys out of order')

        keys.append(key)
        previous = key

    return keys


def _check_layer(cid: CID, keys: t.List[str], expected_layer: t.Optional[int], has_left: bool) -> int:
    layers = {key_layer(key.encode()) for key in keys}
    if len(layers) > 1:
        raise InvalidTreeError(f'MST node {cid} has keys on different layers')

    layer = layers.pop() if layers else expected_layer
    if layer is None:  # root without keys
        if has_left:
            raise InvalidTreeError(f'MST root {cid} only points to a subtree')

        return 0

    if expected_layer is not None and layer != expected_layer:
        raise InvalidTreeError(f'MST node {cid} is on layer {layer}, expected {expected_layer}')

    return layer


def record_cids(root: CID, read: ReadBlock) -> t.Set[CID]:
    """Get the CID of every record in the tree, checking only the shape of the nodes."""
    cids: t.Set[CID] = set()
    seen: t.Set[CID] = set()
    todo = [root]
    while todo:
        cid = todo.pop()
        if cid in seen:
            raise InvalidTreeError(f'MST node {cid} is referenced more than once')

        seen.add(cid)
        data = read(cid)
        if not _is_node(data):
            raise InvalidTreeError(f'Block {cid} is not an MST node')

        if data['l'] is not None:
            todo.append(data['l'])
        for entry in data['e']:
            cids.add(entry['v'])
            if entry['t'] is not None:
                todo.append(entry['t'])

    return cids


class Leaf(t.NamedTuple):
    key: str
    cid: CID


Entry = t.Union[Leaf, 'Node']


class Node:
    """MST node, read and checked on first use."""

    def __init__(self, cid: CID, read: ReadBlock, layer: t.Optional[int] = None) -> None:
        self.cid = cid
        self._read = read
        self._expected_layer = layer  # None for the root
        self._parsed: t.Optional[t.Tuple[int, t.List[Entry]]] = None

    @property
    def layer(self) -> int:
        """Get layer."""
        return self._load()[0]

    @property
    def entries(self) -> t.List[Entry]:
        """Get keys and subtrees in key order."""
        return self._load()[1]

    def find(self, key: str) -> t.Optional[CID]:
        """Find the CID stored under `key`."""
        node: t.Optional[Node] = self
        while node is not None:
            subtree = None
            for entry in node.entries:
                if isinstance(entry, Node):
                    subtree = entry
                elif entry.key == key:
                    return entry.cid
                elif entry.key > key:
                    break
                else:
                    subtree = None

            node = subtree

        return None

    def last_key(self) -> str:
        """Get the highest key of the subtree."""
        node = self
        while True:
            if not node.entries:
                raise InvalidTreeError(f'MST node {node.cid} is empty')

            entry = node.entries[-1]
            if isinstance(entry, Leaf):
                return entry.key

            node = entry

    def _load(self) -> t.Tuple[int, t.List[Entry]]:
        if self._parsed is None:
            self._parsed = self._parse(self._read(self.cid))

        return self._parsed

    def _parse(self, data: t.Any) -> t.Tuple[int, t.List[Entry]]:
        layer, keys, values, subtrees = parse_node(self.cid, data, self._expected_layer)

        entries: t.List[Entry] = []
        if subtrees[0] is not None:
            entries.append(Node(subtrees[0], self._read, layer - 1))
        for key, value, subtree in zip(keys, values, subtrees[1:]):
            entries.append(Leaf(key, value))
            if subtree is not None:
                entries.append(Node(subtree, self._read, layer - 1))

        return layer, entries


def _is_node(data: t.Any) -> bool:
    return (
        isinstance(data, dict)
        and _is_optional_cid(data.get('l'))
        and 'l' in data
        and isinstance(data.get('e'), list)
        and all(map(_is_entry, data['e']))
    )


def _is_entry(entry: t.Any) -> bool:
    return (
        isinstance(entry, dict)
        and _is_optional_cid(entry.get('t'))
        and 't' in entry
        and type(entry.get('p')) is int  # not a bool
        and isinstance(entry.get('k'), bytes)
        and isinstance(entry.get('v'), CID)
    )


def _is_optional_cid(value: t.Any) -> bool:
    return value is None or isinstance(value, CID)


class Walker:
    """In-order cursor over a tree that can step over a whole subtree."""

    def __init__(self, root: Node) -> None:
        self.current: t.Optional[Entry] = root
        self._path: t.List[t.Tuple[Node, int]] = []  # entered nodes and the index of their current entry
        self._last_key = ''

    @property
    def layer(self) -> int:
        """Get the layer of the node being walked."""
        if self._path:
            return self._path[-1][0].layer
        if isinstance(self.current, Node):
            return self.current.layer + 1

        raise InvalidTreeError('Walk is done')

    def key_after(self) -> t.Optional[str]:
        """Get the key just after the current subtree."""
        for node, index in reversed(self._path):
            if index + 1 < len(node.entries):
                return t.cast('Leaf', node.entries[index + 1]).key  # subtrees are never next to each other

        return None

    def step_over(self) -> None:
        while self._path:
            node, index = self._path.pop()
            if index + 1 < len(node.entries):
                self._path.append((node, index + 1))
                self._move_to(node.entries[index + 1])
                return

        self.current = None

    def step_into(self) -> None:
        node = self.current
        if not isinstance(node, Node):
            raise InvalidTreeError('Cannot step into a key')

        if node.entries:
            self._path.append((node, 0))
            self._move_to(node.entries[0])
        elif self._path:
            raise InvalidTreeError(f'MST node {node.cid} is empty')
        else:
            self.current = None  # empty tree

    def advance(self) -> None:
        if isinstance(self.current, Leaf):
            self.step_over()
        else:
            self.step_into()

    def drain(self) -> t.Iterator[Entry]:
        while self.current is not None:
            yield self.current
            self.advance()

    def _move_to(self, entry: Entry) -> None:
        if isinstance(entry, Leaf):
            if entry.key <= self._last_key:
                raise InvalidTreeError(f'MST keys out of order at {entry.key}')

            self._last_key = entry.key

        self.current = entry


class TreeDiff:
    """Keys and nodes that differ between two trees."""

    def __init__(self) -> None:
        self.created: t.Dict[str, CID] = {}
        self.updated: t.Dict[str, t.Tuple[CID, CID]] = {}  # key -> (old, new)
        self.deleted: t.Dict[str, CID] = {}
        self.new_nodes: t.Dict[CID, None] = {}
        self.removed_nodes: t.Dict[CID, None] = {}

    def add(self, entry: Entry) -> None:
        if isinstance(entry, Leaf):
            self.created[entry.key] = entry.cid
        else:
            self.new_nodes[entry.cid] = None

    def remove(self, entry: Entry) -> None:
        if isinstance(entry, Leaf):
            self.deleted[entry.key] = entry.cid
        else:
            self.removed_nodes[entry.cid] = None

    def compare(self, old: Leaf, new: Leaf) -> None:
        if old.cid != new.cid:
            self.updated[old.key] = (old.cid, new.cid)

    def written_records(self) -> t.Dict[CID, None]:
        return dict.fromkeys([*self.created.values(), *(new for _, new in self.updated.values())])

    def dropped_records(self) -> t.Set[CID]:
        return {*self.deleted.values(), *(old for old, _ in self.updated.values())}

    def settle(self) -> None:
        for key in self.created.keys() & self.deleted.keys():
            self.compare(Leaf(key, self.deleted.pop(key)), Leaf(key, self.created.pop(key)))
        for cid in self.new_nodes.keys() & self.removed_nodes.keys():
            del self.new_nodes[cid], self.removed_nodes[cid]


def diff_trees(old: Node, new: Node) -> TreeDiff:
    """Diff two trees, stepping over the subtrees they share."""
    diff = TreeDiff()
    left, right = Walker(old), Walker(new)
    while True:
        a, b = left.current, right.current
        if a is None or b is None:
            break

        if isinstance(a, Leaf) and isinstance(b, Leaf):
            _compare_keys(diff, left, right, a, b)
        elif left.layer != right.layer:
            _align_layers(diff, left, right, a, b)
        elif isinstance(a, Node) and isinstance(b, Node) and a.cid == b.cid:
            _check_shared_subtree(left, right, b)
            left.step_over()
            right.step_over()
        else:
            if isinstance(a, Node):
                diff.remove(a)
                left.step_into()
            if isinstance(b, Node):
                diff.add(b)
                right.step_into()

    for entry in left.drain():
        diff.remove(entry)
    for entry in right.drain():
        diff.add(entry)

    diff.settle()

    return diff


def _check_shared_subtree(left: Walker, right: Walker, subtree: Node) -> None:
    """Check that a skipped subtree ends before the next key of the new tree.

    It does in the old tree, so only a closer next key needs a look inside.
    """
    old_after, after = left.key_after(), right.key_after()
    if after is not None and (old_after is None or after < old_after) and subtree.last_key() >= after:
        raise InvalidTreeError(f'MST subtree {subtree.cid} is out of order with key {after}')


def _compare_keys(diff: TreeDiff, left: Walker, right: Walker, a: Leaf, b: Leaf) -> None:
    if a.key <= b.key:
        left.advance()
    if b.key <= a.key:
        right.advance()

    if a.key == b.key:
        diff.compare(a, b)
    elif a.key < b.key:
        diff.remove(a)
    else:
        diff.add(b)


def _align_layers(diff: TreeDiff, left: Walker, right: Walker, a: Entry, b: Entry) -> None:
    if left.layer > right.layer:
        if isinstance(a, Leaf):
            diff.add(b)
            right.advance()
        else:
            diff.remove(a)
            left.step_into()
    elif isinstance(b, Leaf):
        diff.remove(a)
        left.advance()
    else:
        diff.add(b)
        right.step_into()
