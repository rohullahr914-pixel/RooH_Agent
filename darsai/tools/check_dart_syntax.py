"""Optional syntax-only check. This does not replace flutter analyze/test/build."""
from pathlib import Path
from tree_sitter import Language, Parser
import tree_sitter_dart

parser = Parser(Language(tree_sitter_dart.language()))
root = Path(__file__).resolve().parents[1] / 'mobile'
errors = []
for path in [*root.glob('lib/*.dart'), *root.glob('test/*.dart')]:
    tree = parser.parse(path.read_bytes())
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        if node.type == 'ERROR' or node.is_missing:
            errors.append(f'{path.relative_to(root)}:{node.start_point.row+1}:{node.start_point.column+1}: {node.type}: {node.text[:80]!r}')
        stack.extend(node.children)
if errors:
    print('\n'.join(errors))
    raise SystemExit(1)
print('Dart syntax trees parsed without errors. Types, Flutter APIs and runtime behavior remain unverified.')
