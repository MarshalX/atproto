import typing as t
from bisect import bisect_left

from atproto_core.cid import CID

from atproto_repo._blocks import Blocks, block_cid
from atproto_repo._mst import is_valid_key, key_layer, parse_node
from atproto_repo.exceptions import InvalidTreeError, InvalidWriteError, MissingBlockError

_LAST_KEY: t.Final = '\x7f'  # greater than any valid key


class _Stub(t.NamedTuple):
    """Subtree that was not read yet."""

    cid: CID
    layer: t.Optional[int] = None  # None for the root: only its keys tell the layer
    after: str = ''
    before: str = _LAST_KEY


class _Node:
    """Node that is never changed: a write makes new nodes on the path to the key.

    The subtree at an index holds the keys before the key at that index, so there is one more subtree than keys.
    """

    __slots__ = ('cid', 'keys', 'layer', 'subtrees', 'values')

    def __init__(
        self,
        layer: int,
        keys: t.List[str],
        values: t.List[CID],
        subtrees: t.List['_Subtree'],
        cid: t.Optional[CID] = None,
    ) -> None:
        self.layer = layer
        self.keys = keys
        self.values = values
        self.subtrees = subtrees
        self.cid = cid  # None until the node is encoded

    @property
    def is_empty(self) -> bool:
        return not self.keys and self.subtrees[0] is None

    def find(self, key: str) -> t.Tuple[int, bool]:
        """Get the index of the key, or of the subtree it belongs to, and whether the key is here."""
        index = bisect_left(self.keys, key)
        return index, index < len(self.keys) and self.keys[index] == key

    def with_value(self, index: int, value: CID) -> '_Node':
        values = [*self.values[:index], value, *self.values[index + 1 :]]
        return _Node(self.layer, self.keys, values, self.subtrees)

    def with_subtree(self, index: int, subtree: '_Subtree') -> '_Node':
        subtrees = [*self.subtrees[:index], subtree, *self.subtrees[index + 1 :]]
        return _Node(self.layer, self.keys, self.values, subtrees)


_Subtree = t.Union[_Node, _Stub, None]


def _empty_node(layer: int) -> _Node:
    return _Node(layer, [], [], [None])


def _check_key(key: str) -> None:
    if not is_valid_key(key):
        raise InvalidWriteError(f'Not a valid repo path: {key}')


def _common_prefix_len(a: str, b: str) -> int:
    low, high = 0, min(len(a), len(b))
    while low < high:
        middle = (low + high + 1) // 2
        if a[low:middle] == b[low:middle]:
            low = middle
        else:
            high = middle - 1

    return low


class MutableTree:
    """Merkle search tree of a repository: a map from `collection/rkey` to the CID of a record.

    The blocks may be a part of the tree, such as the ones of a firehose event. Nodes are read on first use, and
    a node that is needed but missing raises :class:`atproto_repo.exceptions.MissingBlockError`. A failed call
    does not change the tree.

    Every method may raise :class:`atproto_repo.exceptions.InvalidTreeError` for a malformed node. The blocks must
    match their CIDs: this is not checked here.

    Example:
        >>> tree = MutableTree(car.blocks, commit.data)
        >>> tree.insert('app.bsky.feed.post/3kaaaaaaaaa22', record_cid)
        >>> tree.root_cid

    Args:
        blocks: Decoded blocks by CID. They are not changed.
        root: Root of the tree in `blocks`. An empty tree by default.
    """

    def __init__(self, blocks: t.Optional[Blocks] = None, root: t.Optional[CID] = None) -> None:
        self._blocks: Blocks = {} if blocks is None else blocks
        self._new_blocks: t.Dict[CID, t.Any] = {}
        self._loaded: t.Dict[_Stub, _Node] = {}
        self._root: t.Union[_Node, _Stub] = _empty_node(0) if root is None else _Stub(root)

    def copy(self) -> 'MutableTree':
        """Get an independent copy. It is cheap: the nodes are shared."""
        tree = MutableTree(self._blocks)
        tree._root = self._root
        tree._new_blocks = dict(self._new_blocks)
        tree._loaded = dict(self._loaded)

        return tree

    @property
    def root_cid(self) -> CID:
        """Get CID of the root.

        Raises:
            :class:`atproto_repo.exceptions.MissingBlockError`: If the top of the tree is unknown.
        """
        root = self._root
        if isinstance(root, _Stub):
            return root.cid

        while not root.keys and root.subtrees[0] is not None:
            root = self._load(root.subtrees[0])

        self._root = root

        return self._encode(root)

    @property
    def new_blocks(self) -> t.Dict[CID, t.Any]:
        """Get the nodes made by the writes, in no particular order."""
        _ = self.root_cid

        return dict(self._new_blocks)

    def get(self, key: str) -> t.Optional[CID]:
        """Get the CID of a record.

        Args:
            key: Path of the record, `collection/rkey`.

        Returns:
            The CID, or None if the tree proves that the record does not exist.

        Raises:
            :class:`atproto_repo.exceptions.MissingBlockError`: If a node on the path to the key is missing.
        """
        node: t.Optional[_Node] = self._load(self._root)
        while node is not None:
            index, found = node.find(key)
            if found:
                return node.values[index]

            node = self._load_optional(node.subtrees[index])

        return None

    def insert(self, key: str, cid: CID) -> None:
        """Add a record.

        Args:
            key: Path of the record, `collection/rkey`.
            cid: CID of the record.

        Raises:
            :class:`atproto_repo.exceptions.InvalidWriteError`: If the key is invalid or already in the tree.
            :class:`atproto_repo.exceptions.MissingBlockError`: If a node that has to change is missing.
        """
        _check_key(key)
        layer = key_layer(key.encode())

        root = self._load(self._root)
        if root.is_empty:
            root = _empty_node(layer)
        while root.layer < layer:
            root = _Node(root.layer + 1, [], [], [root])

        self._root = self._insert(root, layer, key, cid)

    def update(self, key: str, cid: CID) -> CID:
        """Replace the CID of a record.

        Args:
            key: Path of the record, `collection/rkey`.
            cid: New CID of the record.

        Returns:
            The previous CID.

        Raises:
            :class:`atproto_repo.exceptions.InvalidWriteError`: If the key is not in the tree.
            :class:`atproto_repo.exceptions.MissingBlockError`: If a node on the path to the key is missing.
        """
        self._root, previous = self._update(self._load(self._root), key, cid)
        return previous

    def remove(self, key: str) -> CID:
        """Remove a record.

        Args:
            key: Path of the record, `collection/rkey`.

        Returns:
            The CID the record had.

        Raises:
            :class:`atproto_repo.exceptions.InvalidWriteError`: If the key is not in the tree.
            :class:`atproto_repo.exceptions.MissingBlockError`: If a node that has to change is missing.
        """
        self._root, previous = self._remove(self._load(self._root), key)
        return previous

    def path_blocks(self, key: str) -> t.Dict[CID, t.Any]:
        """Get the nodes from the root to a key, which prove that it is present or absent."""
        _ = self.root_cid

        blocks: t.Dict[CID, t.Any] = {}
        node: t.Optional[_Node] = self._load(self._root)
        while node is not None:
            self._collect(node, blocks)
            index, found = node.find(key)
            node = None if found else self._load_optional(node.subtrees[index])

        return blocks

    def covering_blocks(self, key: str) -> t.Dict[CID, t.Any]:
        """Get the nodes needed to undo a write of a key: the path to it and the edges of the subtrees around it."""
        blocks = self.path_blocks(key)

        node: t.Optional[_Node] = self._load(self._root)
        while node is not None:
            index, found = node.find(key)
            if found:
                self._collect_edge(node.subtrees[index], -1, blocks)
                self._collect_edge(node.subtrees[index + 1], 0, blocks)
                break

            node = self._load_optional(node.subtrees[index])

        return blocks

    def _read_node(self, stub: _Stub) -> _Node:
        cid, parent_layer, after, before = stub
        data = self._blocks.get(cid)
        if data is None:
            raise MissingBlockError(cid)

        layer, keys, values, links = parse_node(cid, data, parent_layer)
        if keys and not (after < keys[0] and keys[-1] < before):
            raise InvalidTreeError(f'MST node {cid} has keys outside the range of its parent')

        bounds = [after, *keys, before]
        subtrees: t.List[_Subtree] = [
            None if link is None else _Stub(link, layer - 1, bounds[index], bounds[index + 1])
            for index, link in enumerate(links)
        ]

        return _Node(layer, keys, values, subtrees, cid)

    def _load(self, subtree: t.Union[_Node, _Stub]) -> _Node:
        if isinstance(subtree, _Node):
            return subtree

        node = self._loaded.get(subtree)
        if node is None:
            node = self._read_node(subtree)
            if node.is_empty and subtree.layer is not None:
                raise InvalidTreeError(f'MST node {subtree.cid} is empty')

            self._loaded[subtree] = node

        return node

    def _load_optional(self, subtree: _Subtree) -> t.Optional[_Node]:
        return None if subtree is None else self._load(subtree)

    def _insert(self, node: _Node, layer: int, key: str, cid: CID) -> _Node:
        index, found = node.find(key)
        if found:
            raise InvalidWriteError(f'Record {key} already exists')

        if node.layer > layer:
            child = self._load_optional(node.subtrees[index]) or _empty_node(node.layer - 1)
            return node.with_subtree(index, self._insert(child, layer, key, cid))

        left, right = self._split(node.subtrees[index], key)

        return _Node(
            layer,
            [*node.keys[:index], key, *node.keys[index:]],
            [*node.values[:index], cid, *node.values[index:]],
            [*node.subtrees[:index], left, right, *node.subtrees[index + 1 :]],
        )

    def _split(self, subtree: _Subtree, key: str) -> t.Tuple[_Subtree, _Subtree]:
        """Split a subtree into the keys before and after a key that it does not have."""
        node = self._load_optional(subtree)
        if node is None:
            return None, None

        index, _ = node.find(key)
        inner_left, inner_right = self._split(node.subtrees[index], key)
        left = _Node(node.layer, node.keys[:index], node.values[:index], [*node.subtrees[:index], inner_left])
        right = _Node(node.layer, node.keys[index:], node.values[index:], [inner_right, *node.subtrees[index + 1 :]])
        if left.is_empty:
            return None, node
        if right.is_empty:
            return node, None

        return left, right

    def _update(self, node: _Node, key: str, cid: CID) -> t.Tuple[_Node, CID]:
        index, found = node.find(key)
        if found:
            return node.with_value(index, cid), node.values[index]

        child, previous = self._update(self._load_for_write(node.subtrees[index], key), key, cid)

        return node.with_subtree(index, child), previous

    def _remove(self, node: _Node, key: str) -> t.Tuple[_Node, CID]:
        index, found = node.find(key)
        if not found:
            child, previous = self._remove(self._load_for_write(node.subtrees[index], key), key)
            return node.with_subtree(index, None if child.is_empty else child), previous

        merged = self._merge(node.subtrees[index], node.subtrees[index + 1])
        rest = _Node(
            node.layer,
            [*node.keys[:index], *node.keys[index + 1 :]],
            [*node.values[:index], *node.values[index + 1 :]],
            [*node.subtrees[:index], merged, *node.subtrees[index + 2 :]],
        )

        return rest, node.values[index]

    def _load_for_write(self, subtree: _Subtree, key: str) -> _Node:
        if subtree is None:
            raise InvalidWriteError(f'Record {key} does not exist')

        return self._load(subtree)

    def _merge(self, left: _Subtree, right: _Subtree) -> _Subtree:
        """Merge two subtrees that lose the key between them."""
        # a subtree that stays alone may still hide the removed key, or keys on its wrong side
        if left is None:
            self._read_edge(right, 0)
            return right
        if right is None:
            self._read_edge(left, -1)
            return left

        left, right = self._load(left), self._load(right)

        return _Node(
            left.layer,
            [*left.keys, *right.keys],
            [*left.values, *right.values],
            [*left.subtrees[:-1], self._merge(left.subtrees[-1], right.subtrees[0]), *right.subtrees[1:]],
        )

    def _read_edge(self, subtree: _Subtree, side: t.Literal[0, -1]) -> t.List[_Node]:
        """Read the nodes along one side of a subtree, which checks that its keys are in the range of its parent."""
        nodes: t.List[_Node] = []
        node = self._load_optional(subtree)
        while node is not None:
            nodes.append(node)
            node = self._load_optional(node.subtrees[side])

        return nodes

    def _encode(self, node: _Node) -> CID:
        if node.cid is not None:
            return node.cid

        links = [self._link(subtree) for subtree in node.subtrees]
        entries: t.List[t.Dict[str, t.Any]] = []
        previous = ''
        for key, value, link in zip(node.keys, node.values, links[1:]):
            prefix = _common_prefix_len(previous, key)
            entries.append({'p': prefix, 'k': key[prefix:].encode(), 'v': value, 't': link})
            previous = key

        data = {'l': links[0], 'e': entries}
        node.cid = block_cid(data)
        self._new_blocks[node.cid] = data

        return node.cid

    def _link(self, subtree: _Subtree) -> t.Optional[CID]:
        if isinstance(subtree, _Node):
            return self._encode(subtree)

        return None if subtree is None else subtree.cid

    def _collect(self, node: _Node, blocks: t.Dict[CID, t.Any]) -> None:
        cid = self._encode(node)
        blocks[cid] = self._new_blocks[cid] if cid in self._new_blocks else self._blocks[cid]

    def _collect_edge(self, subtree: _Subtree, side: t.Literal[0, -1], blocks: t.Dict[CID, t.Any]) -> None:
        for node in self._read_edge(subtree, side):
            self._collect(node, blocks)
